# 该文件由 Cursor 自动生成
"""Stage 3.8: Persist（章节落盘）。

把已 CONFIRMED 状态的章节，按 scene 顺序拼接 SceneDraft.body，
落盘为 manuscript/<chapterId>.md（人读最终版）。

输出文件：
- manuscript/<chapterId>.md          章节最终版（YAML frontmatter + 正文）
- manuscript/<chapterId>.meta.json   章节元信息（id / title / wordCount / sceneIds / 等）
- manuscript/INDEX.md                自动生成的全书章节索引（追加/重写）

事件：bible_revision，summary "Persisted ch-ep01 to manuscript"。
状态：chapter.status → PERSISTED，落 persistedAt。

前置：
- chapter.status == CONFIRMED；
- drafts/<ch>/scene-*.json 全部存在（按 sceneId 顺序拼接）。
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config import GlobalConfig, ProjectConfig
from ..errors import StageError
from ..events import append_event
from . import _chapter_state as cs
from . import window_audit as window_audit_stage


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    chapter_id: str,
    force: bool = False,
) -> dict[str, Any]:
    chapter = cs.get_chapter(project.project_root, chapter_id)
    if chapter is None:
        raise StageError(f"chapters.json 找不到 {chapter_id}。")
    status = chapter.get("status", "")
    if status not in ("CONFIRMED", "PERSISTED"):
        raise StageError(
            f"chapter.status={status}，必须为 CONFIRMED 才能落盘到 manuscript。"
            "请先跑 novel-cli review ... 选 accept。"
        )
    if status == "PERSISTED" and not force:
        raise StageError(
            f"chapter {chapter_id} 已是 PERSISTED。用 --force 强制重写。"
        )

    drafts_dir = project.project_root / "drafts" / chapter_id
    scene_files = sorted(drafts_dir.glob("scene-*.json"))
    if not scene_files:
        raise StageError(f"{drafts_dir} 下没有 scene-*.json。")

    scenes: list[dict[str, Any]] = []
    for f in scene_files:
        d = json.loads(f.read_text(encoding="utf-8"))
        # 按 id 中的 index 部分排序（scene-ep01-01 / scene-ep01-02 …）
        scenes.append(d)
    scenes.sort(key=lambda s: _scene_sort_key(s.get("id", "")))

    manuscript_dir = project.project_root / "manuscript"
    manuscript_dir.mkdir(parents=True, exist_ok=True)
    md_path = manuscript_dir / f"{chapter_id}.md"
    meta_path = manuscript_dir / f"{chapter_id}.meta.json"

    if md_path.exists() and not force and status != "PERSISTED":
        raise StageError(
            f"{md_path.relative_to(project.project_root)} 已存在但 chapter 未 PERSISTED。"
            "用 --force 覆盖。"
        )

    total_words = sum(int(s.get("wordCount") or 0) for s in scenes)
    md_text = _render_chapter_markdown(chapter, scenes, total_words)
    md_path.write_text(md_text, encoding="utf-8")

    meta = {
        "id": chapter_id,
        "projectId": project.id,
        "title": chapter.get("title", ""),
        "index": chapter.get("index"),
        "actId": chapter.get("actId"),
        "summary": chapter.get("summary", ""),
        "storyTimeStart": chapter.get("storyTimeStart"),
        "storyTimeEnd": chapter.get("storyTimeEnd"),
        "participantIds": chapter.get("participantIds", []),
        "scenes": [
            {
                "id": s.get("id"),
                "beatId": s.get("beatId"),
                "wordCount": s.get("wordCount", 0),
                "draftVersion": s.get("draftVersion", 1),
                "pov": s.get("pov"),
            }
            for s in scenes
        ],
        "wordCount": total_words,
        "persistedAt": _now(),
    }
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    # 重建全书 INDEX
    _rebuild_index(project, manuscript_dir)

    # 事件
    append_event(
        project.project_root,
        kind="bible_revision",
        project_id=project.id,
        summary=f"Persisted: {chapter_id} → manuscript/{chapter_id}.md（{total_words} 字）",
        story_time=chapter.get("storyTimeEnd") or "INIT",
        source_refs={
            "agentId": "persist-stage",
            "stageId": "delivery",
            "chapterId": chapter_id,
        },
        tags=["persist", chapter_id],
    )

    # 状态推进：CONFIRMED → PERSISTED
    cs.safe_set_status(project.project_root, chapter_id, "PERSISTED")

    window_report: dict[str, Any] | None = None
    if window_audit_stage.should_trigger_window_audit(project, chapter):
        try:
            window_report = window_audit_stage.run(
                project=project,
                global_config=global_config,
                chapter_id=chapter_id,
            )
        except StageError:
            window_report = {"pass": False, "error": "window 审计失败"}

    return {
        "chapter_id": chapter_id,
        "md_path": md_path,
        "meta_path": meta_path,
        "word_count": total_words,
        "scene_count": len(scenes),
        "windowAudit": window_report,
    }


# ─── helpers ─────────────────────────────────────────────────


_SCENE_IDX = re.compile(r"-(\d+)$")


def _scene_sort_key(scene_id: str) -> int:
    m = _SCENE_IDX.search(scene_id)
    return int(m.group(1)) if m else 999999


def _render_chapter_markdown(
    chapter: dict[str, Any],
    scenes: list[dict[str, Any]],
    total_words: int,
) -> str:
    title = chapter.get("title", chapter.get("id", ""))
    summary = chapter.get("summary", "")
    parts: list[str] = [
        "---",
        f"id: {chapter.get('id')}",
        f"title: {title}",
        f"index: {chapter.get('index')}",
        f"wordCount: {total_words}",
        f"sceneIds: {[s.get('id') for s in scenes]}",
        f"persistedAt: {_now()}",
        "---",
        "",
        f"# 第 {chapter.get('index', '?')} 章 · {title}",
        "",
    ]
    if summary:
        parts.append(f"> {summary}")
        parts.append("")

    # 场景之间用空行 + 三个 ◆ 作分隔
    for i, s in enumerate(scenes):
        body = (s.get("body") or "").strip()
        if not body:
            continue
        if i > 0:
            parts.append("")
            parts.append("◆ ◆ ◆")
            parts.append("")
        parts.append(body)

    return "\n".join(parts) + "\n"


def _rebuild_index(project: ProjectConfig, manuscript_dir: Path) -> None:
    """扫描 manuscript/<ch>.meta.json，生成 INDEX.md（章节速查目录）。"""
    metas = sorted(manuscript_dir.glob("ch-ep*.meta.json"))
    if not metas:
        return
    lines = [
        f"# 《{project.title}》— 章节索引",
        "",
        f"> 项目：`{project.id}`  |  自动生成于 {_now()}",
        "",
        "| 章节 | 标题 | 字数 | 场景数 |",
        "| --- | --- | ---: | ---: |",
    ]
    total_words = 0
    for mp in metas:
        m = json.loads(mp.read_text(encoding="utf-8"))
        cid = m.get("id")
        title = m.get("title", "")
        wc = int(m.get("wordCount") or 0)
        sc = len(m.get("scenes") or [])
        total_words += wc
        lines.append(f"| [{cid}]({cid}.md) | {title} | {wc} | {sc} |")
    lines.append("")
    lines.append(f"**全书累计字数（已落盘）：{total_words}**")
    (manuscript_dir / "INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
