# 该文件由 Cursor 自动生成
"""Stage 3.7: Revision（章节级，依赖一份或多份 RevisionBrief）。

输入：
- drafts/<chapter_id>/<scene>.json    旧版 SceneDraft
- reviews/<chapter_id>/<rb-*.json>    RevisionBrief（默认取最新一份，可显式 --brief 指定）
- bible/*                              World / Style / Characters
- state/current.json（动态重放）

流程：
1. 加载 brief（最新或指定）+ 旧版 scene drafts
2. 按 brief.items.target.ref 把 items 分配到各 scene
3. 对每个有 items 的 scene：
   - 决定 granularity（auto / minor_fix / scene_rewrite）
   - 调 ReviserAgent
   - 写新版到 drafts/<ch>/revisions/v<N>/<scene>.json
   - 覆盖 drafts/<ch>/<scene>.json 与 .draft.md
   - 落事件
4. 找最近的 ReviewSession，把 revisionRoundCount +1、append "REVISING" → "AI_VALIDATED" 之间的过程消息

落盘：
- drafts/<ch>/revisions/v<N>/<scene>.json          永久档
- drafts/<ch>/revisions/v<N>/<scene>.draft.md      永久档（人读）
- drafts/<ch>/<scene>.json                          覆盖为最新
- drafts/<ch>/<scene>.draft.md                      同上

事件：bible_revision，summary 含修订哪些 scene + 处理多少 item。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from ..agents import AgentContext
from ..agents.reviser import ReviserAgent
from ..config import GlobalConfig, ProjectConfig
from ..errors import StageError
from ..events import append_event, materialize_current_snapshot
from ..llm import LLMClient
from . import _chapter_state as cs

SCENE_REWRITE_THRESHOLD = 3  # items >= 阈值 → scene_rewrite


def run(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    llm: LLMClient,
    chapter_id: str,
    brief_id: str | None = None,
    granularity_mode: str = "auto",  # auto / minor_fix / scene_rewrite
) -> dict[str, Any]:
    """跑一次章节修订，返回 { brief, revised_scenes: [...], skipped_scenes: [...] }。"""
    if granularity_mode not in ("auto", "minor_fix", "scene_rewrite"):
        raise StageError(f"无效 granularity 模式：{granularity_mode}")

    drafts_dir = project.project_root / "drafts" / chapter_id
    if not drafts_dir.exists():
        raise StageError(f"{drafts_dir} 不存在，请先有章节草稿与 review 决策。")

    reviews_dir = project.project_root / "reviews" / chapter_id
    brief, brief_path = _load_brief(reviews_dir, brief_id)

    if brief.get("overallIntent") in ("accept", "abort", "discuss"):
        raise StageError(
            f"RevisionBrief.overallIntent={brief.get('overallIntent')}，"
            "不应触发修订（仅 minor_fix / rewrite 走本流程）。"
        )

    # 加载所有旧版 scene
    scene_files = sorted(drafts_dir.glob("scene-*.json"))
    if not scene_files:
        raise StageError(f"{drafts_dir} 下没有 scene-*.json。")
    drafts_by_id: dict[str, dict[str, Any]] = {}
    for f in scene_files:
        d = json.loads(f.read_text(encoding="utf-8"))
        drafts_by_id[d["id"]] = d

    # 按 target.ref 把 items 分配到 scene_id
    items_by_scene: dict[str, list[dict[str, Any]]] = {}
    for it in brief.get("items", []):
        sid = _resolve_scene_id(it, drafts_by_id)
        if not sid:
            continue
        items_by_scene.setdefault(sid, []).append(it)

    if not items_by_scene:
        raise StageError(
            "RevisionBrief.items 没有任何条目能定位到现有 scene。"
            "请检查 brief 的 target.ref 是否含有合法 scene id。"
        )

    # 加载 bible / style / characters / beats
    bible = project.project_root / "bible"
    world_setting = json.loads((bible / "world.json").read_text(encoding="utf-8"))
    style = json.loads((bible / "style.json").read_text(encoding="utf-8"))
    chapters = json.loads((project.project_root / "chapters" / "chapters.json").read_text(encoding="utf-8"))
    chapter = next((c for c in chapters if c.get("id") == chapter_id), None)
    if chapter is None:
        raise StageError(f"chapters.json 里找不到 {chapter_id}。")

    beats_p = project.project_root / "beats" / f"{chapter_id}.json"
    beats = json.loads(beats_p.read_text(encoding="utf-8")) if beats_p.exists() else []
    beat_by_id = {b.get("id"): b for b in beats if isinstance(b, dict)}

    pids = set(chapter.get("participantIds", []))
    chars_dir = bible / "characters"
    relevant_chars: list[dict[str, Any]] = []
    if chars_dir.exists():
        for f in sorted(chars_dir.glob("*.json")):
            c = json.loads(f.read_text(encoding="utf-8"))
            if c.get("id") in pids:
                relevant_chars.append(c)

    snapshot = materialize_current_snapshot(project.project_root)
    global_note = (brief.get("globalNote") or brief.get("rawText") or "")[:2048]

    revised_scenes: list[dict[str, Any]] = []
    skipped_scenes: list[str] = []

    for scene_id, items in items_by_scene.items():
        prev = drafts_by_id.get(scene_id)
        if not prev:
            skipped_scenes.append(scene_id)
            continue

        # ★ 修订前先把「当前最新版」备份到 revisions/v<N>/，避免被新版覆盖后旧版丢失
        prev_version = int(prev.get("draftVersion") or 1)
        prev_archive = drafts_dir / "revisions" / f"v{prev_version}" / f"{scene_id}.json"
        if not prev_archive.exists():
            prev_archive.parent.mkdir(parents=True, exist_ok=True)
            prev_archive.write_text(
                json.dumps(prev, ensure_ascii=False, indent=2), encoding="utf-8",
            )
            prev_md = drafts_dir / "revisions" / f"v{prev_version}" / f"{scene_id}.draft.md"
            prev_md.write_text(_to_markdown(prev), encoding="utf-8")

        beat = beat_by_id.get(prev.get("beatId"))
        granularity = _decide_granularity(
            mode=granularity_mode,
            overall_intent=brief.get("overallIntent", "minor_fix"),
            items=items,
        )

        ctx = AgentContext(
            project=project,
            global_config=global_config,
            llm=llm,
            extra={
                "previousDraft": prev,
                "revisionBriefs": [_brief_summary_for_prompt(brief, items)],
                "revisionBriefIds": [brief["id"]],
                "relevantItems": items,
                "globalNote": global_note,
                "granularity": granularity,
                "worldSnapshot": snapshot,
                "worldSetting": world_setting,
                "styleProfile": style,
                "relevantCharacters": relevant_chars,
                "beat": beat or {},
            },
        )
        new_draft = ReviserAgent(ctx).run().payload

        # 落盘永久版本
        new_version = int(new_draft.get("draftVersion") or 2)
        rev_dir = drafts_dir / "revisions" / f"v{new_version}"
        rev_dir.mkdir(parents=True, exist_ok=True)
        (rev_dir / f"{scene_id}.json").write_text(
            json.dumps(new_draft, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (rev_dir / f"{scene_id}.draft.md").write_text(_to_markdown(new_draft), encoding="utf-8")

        # 覆盖最新版（main pointer）
        (drafts_dir / f"{scene_id}.json").write_text(
            json.dumps(new_draft, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (drafts_dir / f"{scene_id}.draft.md").write_text(_to_markdown(new_draft), encoding="utf-8")

        append_event(
            project.project_root,
            kind="bible_revision",
            project_id=project.id,
            summary=(
                f"Revision：{chapter_id} / {scene_id} → v{new_version}"
                f"（{granularity}, {len(items)} items, {new_draft.get('wordCount', 0)} 字）"
            ),
            story_time=(beat or {}).get("storyTime", "INIT"),
            source_refs={
                "agentId": "reviser",
                "stageId": "revision",
                "chapterId": chapter_id,
                "sceneId": scene_id,
                "revisionBriefId": brief["id"],
                "draftVersion": new_version,
            },
            tags=["revision", chapter_id, scene_id, granularity],
        )
        revised_scenes.append(new_draft)

    # 把旧的 ai-validation.json 标记为过期：直接删除即可，让用户重新跑 validate-chapter
    val_path = drafts_dir / "ai-validation.json"
    if val_path.exists():
        val_path.unlink()
    val_md = drafts_dir / "ai-validation.md"
    if val_md.exists():
        val_md.unlink()

    # 更新 ReviewSession（如有）：revisionRoundCount + state
    _bump_session_after_revision(
        reviews_dir=reviews_dir,
        chapter_id=chapter_id,
        brief_id=brief["id"],
        revised_scene_ids=[s["id"] for s in revised_scenes],
    )

    # 状态推进：HUMAN_REQUESTED_REVISION → REVISING（瞬间）→ DRAFTING_DONE
    # 修订完成后回到 DRAFTING_DONE，让用户重新跑 validate-chapter 进入 AI_VALIDATED。
    # 跟踪 currentDraftVersion 方便下游审计。
    max_new_version = max(
        (int(d.get("draftVersion") or 1) for d in revised_scenes), default=1,
    )
    cs.safe_set_status(
        project.project_root, chapter_id, "DRAFTING_DONE",
        current_draft_version=max_new_version,
        note_append=f"revised by brief={brief['id']} ({len(revised_scenes)} scenes)",
    )

    return {
        "brief": brief,
        "brief_path": brief_path,
        "revised_scenes": revised_scenes,
        "skipped_scenes": skipped_scenes,
        "granularity_mode": granularity_mode,
    }


# ─── helpers ─────────────────────────────────────────────────


def _load_brief(reviews_dir: Path, brief_id: str | None) -> tuple[dict[str, Any], Path]:
    if not reviews_dir.exists():
        raise StageError(
            f"{reviews_dir} 不存在；请先跑 novel-cli review ... --mode <m> "
            "选 request_revision 产出 RevisionBrief。"
        )

    candidates = sorted(reviews_dir.glob("rb-*.json"))
    if not candidates:
        raise StageError(
            f"{reviews_dir} 下没有 rb-*.json（RevisionBrief）。"
            "请先用 novel-cli review 选 request_revision 产出 brief。"
        )

    if brief_id:
        target = next((p for p in candidates if p.stem == brief_id), None)
        if not target:
            avail = ", ".join(p.stem for p in candidates)
            raise StageError(f"找不到 brief_id={brief_id}。可用：{avail}")
    else:
        target = max(candidates, key=lambda p: p.stat().st_mtime)
    return json.loads(target.read_text(encoding="utf-8")), target


def _resolve_scene_id(item: dict[str, Any], drafts_by_id: dict[str, dict[str, Any]]) -> str | None:
    """从 item.target.ref 中提取出 sceneId。支持以下形式：
    - scene-ep01-02
    - scene-ep01-02:para-7
    - scene-ep01-02:line-12
    """
    ref = (item.get("target") or {}).get("ref") or ""
    if not ref:
        return None
    base = ref.split(":", 1)[0]
    if base in drafts_by_id:
        return base
    return None


def _decide_granularity(*, mode: str, overall_intent: str, items: list[dict[str, Any]]) -> str:
    if mode != "auto":
        return mode
    if overall_intent == "rewrite":
        return "scene_rewrite"
    relevant = [it for it in items if it.get("severity") in ("must", "should")]
    must_n = sum(1 for it in items if it.get("severity") == "must")
    if len(relevant) >= SCENE_REWRITE_THRESHOLD or must_n >= 2:
        return "scene_rewrite"
    return "minor_fix"


def _brief_summary_for_prompt(brief: dict[str, Any], items_for_scene: list[dict[str, Any]]) -> dict[str, Any]:
    """裁剪 brief 给 LLM：只保留与当前 scene 相关的 items，省 token。"""
    return {
        "id": brief["id"],
        "chapterId": brief.get("chapterId"),
        "overallIntent": brief.get("overallIntent"),
        "globalNote": brief.get("globalNote"),
        "rawText": brief.get("rawText"),
        "appliesToDraftVersion": brief.get("appliesToDraftVersion", 1),
        "items": items_for_scene,
    }


def _bump_session_after_revision(
    *,
    reviews_dir: Path,
    chapter_id: str,
    brief_id: str,
    revised_scene_ids: list[str],
) -> None:
    """把最近一个 ReviewSession 推进到 AI_VALIDATED 前一步（REVISING → 等下次 validate-chapter）。"""
    candidates = sorted(reviews_dir.glob("rs-*.json"))
    if not candidates:
        return
    rs_path = max(candidates, key=lambda p: p.stat().st_mtime)
    s = json.loads(rs_path.read_text(encoding="utf-8"))
    if s.get("chapterId") != chapter_id:
        return
    # 仅在 HUMAN_REQUESTED_REVISION 状态下推进
    if s.get("state") != "HUMAN_REQUESTED_REVISION":
        return
    from . import _session as session_mod
    s["state"] = "REVISING"
    s["revisionRoundCount"] = int(s.get("revisionRoundCount") or 0) + 1
    s.setdefault("draftVersions", []).append(revised_scene_ids)
    # 追加一条 system 消息
    session_mod.append_message(
        s,
        role="reviser",
        content=f"修订完成（brief={brief_id}, {len(revised_scene_ids)} 个场景已更新）；请重新跑 validate-chapter。",
        author="reviser",
    )
    session_mod.save_session(rs_path, s)


def _to_markdown(draft: dict[str, Any]) -> str:
    body = draft.get("body", "")
    meta = {k: v for k, v in draft.items() if k != "body"}
    fm = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False).rstrip()
    return f"---\n{fm}\n---\n\n{body}\n"
