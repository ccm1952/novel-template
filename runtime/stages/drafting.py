# 该文件由 Cursor 自动生成
"""Stage 3: Drafting（按章）。

对 beats/<chapter_id>.json 中的每个 beat 调一次 SceneWriter，产出 SceneDraft。

落盘：
- drafts/<chapter_id>/<scene_id>.json    （主体，schema 校验通过）
- drafts/<chapter_id>/<scene_id>.draft.md（人读，frontmatter + body）

事件：
- 每个场景完成后追加 bible_revision（MVP 复用）
"""
from __future__ import annotations

import json
from typing import Any

import yaml

from ..agents import AgentContext
from ..agents.scene_writer import SceneWriterAgent
from ..config import GlobalConfig, ProjectConfig
from ..errors import StageError
from ..events import append_event, materialize_current_snapshot, replay_until_story_time
from ..llm import LLMClient
from ..beat_chain import build_hook_handoff_directive
from ..rules_prompt import build_rules_prompt_bundle, should_inject_rules_prompt
from ..scene_chain import (
    build_beat_boundary_block,
    detect_completed_events,
    excerpt_tail,
    format_completed_events_block,
    format_prior_scenes_block,
    summarize_scene_for_chain,
)
from ..writing_directives import (
    collect_writing_directives,
    format_directives_for_prompt,
    should_inject_writing_directives,
)
from . import _chapter_state as cs


def run(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    llm: LLMClient,
    chapter_id: str,
    force: bool = False,
) -> list[dict[str, Any]]:
    beats_p = project.project_root / "beats" / f"{chapter_id}.json"
    if not beats_p.exists():
        raise StageError(
            f"缺少 {beats_p.relative_to(project.project_root)}，请先跑 novel-cli beats {project.id} {chapter_id}。"
        )
    beats = json.loads(beats_p.read_text(encoding="utf-8"))
    if not isinstance(beats, list) or not beats:
        raise StageError(f"{beats_p} 内容异常（不是 Beat 数组）。")

    chapters_p = project.project_root / "chapters" / "chapters.json"
    chapters = json.loads(chapters_p.read_text(encoding="utf-8"))
    chapter = next((c for c in chapters if c.get("id") == chapter_id), None)
    if chapter is None:
        raise StageError(f"chapters.json 里找不到 {chapter_id}。")

    ch_status = chapter.get("status")
    _draft_ok = {"BEATS_READY"}
    _redraft_ok = {
        "DRAFTING_DONE", "AI_VALIDATING", "AI_VALIDATED",
        "AWAITING_HUMAN", "ESCALATED_TO_HUMAN", "HUMAN_REQUESTED_REVISION", "REVISING",
    }
    if ch_status not in _draft_ok and not (force and ch_status in _redraft_ok):
        raise StageError(
            f"章节 {chapter_id} 状态为 {ch_status}，不可写正文。"
            f"请先：novel-cli beats → novel-cli review-beats {project.id} {chapter_id} --accept"
            + (f"；或 --force 覆盖已有草稿（当前状态 {ch_status}）" if ch_status in _redraft_ok else "")
        )

    bible = project.project_root / "bible"
    world_setting = json.loads((bible / "world.json").read_text(encoding="utf-8"))
    style = json.loads((bible / "style.json").read_text(encoding="utf-8"))

    pids = set(chapter.get("participantIds", []))
    chars_dir = bible / "characters"
    relevant_chars: list[dict[str, Any]] = []
    if chars_dir.exists():
        for f in sorted(chars_dir.glob("*.json")):
            c = json.loads(f.read_text(encoding="utf-8"))
            if c.get("id") in pids:
                relevant_chars.append(c)

    # 关系档案：单文件 relationships.json。历史上有两种格式：
    #   - preparation 真跑产出：{"items": [...]} 字典 envelope
    #   - examples/short-story-001 / 早期手写：顶层 [...] 裸 list
    # 都兼容，filter 时只保留 dict 元素，避免 LLM 偶尔混入字符串崩 drafting。
    rel_path = bible / "relationships.json"
    all_relationships: list[dict[str, Any]] = []
    if rel_path.exists():
        try:
            raw_rel = json.loads(rel_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raw_rel = None
        if isinstance(raw_rel, dict):
            raw_rel = raw_rel.get("items") or []
        if isinstance(raw_rel, list):
            all_relationships = [r for r in raw_rel if isinstance(r, dict)]

    snapshot_per_beat = bool((project.runtime_options or {}).get("snapshotPerBeat", False))
    snapshot = materialize_current_snapshot(project.project_root)

    writing_directives: list = []
    if should_inject_writing_directives(project.raw):
        writing_directives = collect_writing_directives(
            project_root=project.project_root,
            chapter=chapter,
            scope="chapter",
        )
    writing_directives_text = format_directives_for_prompt(writing_directives)
    rules_prompt_text = ""
    if should_inject_rules_prompt(project.raw):
        rules_prompt_text = build_rules_prompt_bundle(
            project_root=project.project_root,
            project_raw=project.raw,
            chapter=chapter,
        )

    drafts_dir = project.project_root / "drafts" / chapter_id
    drafts_dir.mkdir(parents=True, exist_ok=True)

    written: list[dict[str, Any]] = []
    prior_summaries: list[str] = []
    previous_tail = ""
    beats_by_index = {int(b.get("index", 0)): b for b in beats if b.get("index")}

    for beat in beats:
        scene_id_default = _default_scene_id(chapter_id, beat.get("index", 1))
        out_json = drafts_dir / f"{scene_id_default}.json"
        out_md = drafts_dir / f"{scene_id_default}.draft.md"
        if out_json.exists() and not force:
            # 已写过的场景：复用磁盘版本，但仍纳入章内前序链供后续 beat 承接。
            cached = json.loads(out_json.read_text(encoding="utf-8"))
            written.append(cached)
            prior_summaries.append(summarize_scene_for_chain(cached, beat))
            previous_tail = excerpt_tail(cached.get("body", ""))
            continue

        # 只挑本 beat 的在场角色给 SceneWriter（控制 prompt 体积）
        beat_pids = set(beat.get("participantIds", []))
        beat_chars = [c for c in relevant_chars if c.get("id") in beat_pids]
        # 关系也按 beat 在场角色过滤：from 或 to 中任一在 beat_pids 即视为相关。
        # SceneWriter 写 exitState.relationshipDeltas 时只能从这里选 relationshipId。
        beat_relationships = [
            r for r in all_relationships
            if r.get("from") in beat_pids or r.get("to") in beat_pids
        ]

        if snapshot_per_beat:
            beat_story_time = str(beat.get("storyTime") or chapter.get("storyTimeStart") or "INIT")
            beat_snapshot = replay_until_story_time(project.project_root, beat_story_time)
        else:
            beat_snapshot = snapshot

        beat_idx = int(beat.get("index") or 1)
        prev_beat = beats_by_index.get(beat_idx - 1)
        prev_closing = (prev_beat.get("closingHook") or "").strip() if prev_beat else ""

        ctx = AgentContext(
            project=project, global_config=global_config, llm=llm,
            extra={
                "beat": beat,
                "chapter": chapter,
                "worldSnapshot": beat_snapshot,
                "worldSetting": world_setting,
                "styleProfile": style,
                "relevantCharacters": beat_chars,
                "relevantRelationships": beat_relationships,
                "styleExamples": [],  # MVP：暂不接 retrieve_style_examples
                "writingDirectives": writing_directives,
                "writingDirectivesText": writing_directives_text,
                "rulesPromptText": rules_prompt_text,
                "priorScenesInChapter": format_prior_scenes_block(prior_summaries),
                "previousSceneTail": previous_tail or "（无——本章第一个场景）",
                "previousBeatClosingHook": prev_closing or "（无）",
                "beatBoundaryBlock": build_beat_boundary_block(
                    beat,
                    is_first=not prior_summaries,
                    hook_handoff=build_hook_handoff_directive(prev_beat, beat),
                ),
                "hookHandoffDirective": build_hook_handoff_directive(prev_beat, beat),
                "completedEventsBlock": format_completed_events_block(
                    detect_completed_events(prior_summaries, previous_tail),
                ),
                "isFirstSceneInChapter": not prior_summaries,
            },
        )
        result = SceneWriterAgent(ctx).run()
        draft = result.payload

        prior_summaries.append(summarize_scene_for_chain(draft, beat))
        previous_tail = excerpt_tail(draft.get("body", ""))

        # 写主体 JSON
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")

        # 写人读 markdown
        out_md.write_text(_to_markdown(draft), encoding="utf-8")

        # A 路径 3.3：把 scene 物化进 WorldSnapshot。每个 scene append 一条 scene_confirmed，
        # consequences 来自 draft.exitState（characterEmotions → merge 到角色 emotionalState；
        # relationshipDeltas → relation_update 到 relationships/<id>）。LLM 没填或填错的
        # 条目会被 _build_consequences_from_exit_state 静默过滤，draft 本身仍照常落盘。
        consequences = _build_consequences_from_exit_state(
            draft.get("exitState"),
            beat_participant_ids=beat_pids,
            valid_relationship_ids={r["id"] for r in beat_relationships if r.get("id")},
        )
        scene_participants = list(draft.get("participants") or beat.get("participantIds") or [])
        scene_location = draft.get("location") or beat.get("location")
        scene_summary = (
            beat.get("title")
            or beat.get("purpose")
            or f"{chapter_id} / {draft.get('id')}"
        )[:200]
        append_event(
            project.project_root,
            kind="scene_confirmed",
            project_id=project.id,
            summary=scene_summary,
            story_time=beat.get("storyTime", "INIT"),
            consequences=consequences,
            source_refs={
                "agentId": "scene-writer",
                "stageId": "drafting",
                "chapterId": chapter_id,
                "beatId": beat.get("id"),
                "sceneId": draft.get("id"),
                "draftVersion": draft.get("draftVersion", 1),
            },
            participants=scene_participants,
            location=scene_location,
            tags=["scene_confirmed", chapter_id, draft.get("id", "")],
        )
        written.append(draft)

    # 状态推进：BEATS_READY → DRAFTING_DONE
    if written:
        cs.safe_set_status(project.project_root, chapter_id, "DRAFTING_DONE")

    return written


# ─── helpers ─────────────────────────────────────────────────

_EMOTION_FIELDS = ("mood", "stress", "energy")
_RELATIONSHIP_METRIC_FIELDS = (
    "trust", "affection", "respect", "dependency", "rivalry", "intimacy",
)


def _build_consequences_from_exit_state(
    exit_state: dict[str, Any] | None,
    *,
    beat_participant_ids: set[str],
    valid_relationship_ids: set[str],
) -> list[dict[str, Any]]:
    """SceneDraft.exitState → scene_confirmed.consequences。

    设计取舍：
    - drafting 不强校验 LLM 语义。characterId 不在 beat.participantIds、
      relationshipId 不在 bible/relationships 中的条目，**静默过滤**——
      正文 body 才是主线，事件物化是 best-effort，不能因为 LLM 顺手编了个
      不存在的关系 id 就让整章 drafting 失败。
    - emotion 用 `merge` op：mood/stress/energy 累加覆盖角色 core.emotionalState。
    - relationship 用 `relation_update` op：value 是 metrics delta，
      events.py 会累加并 clip 到合法区间。
    - 空 exit_state（缺失 / 空对象 / 数组全空）合法，返回 []。
    """
    if not isinstance(exit_state, dict):
        return []
    out: list[dict[str, Any]] = []

    for ce in exit_state.get("characterEmotions") or []:
        if not isinstance(ce, dict):
            continue
        cid = ce.get("characterId")
        if not cid or cid not in beat_participant_ids:
            continue
        emo = {k: ce[k] for k in _EMOTION_FIELDS if ce.get(k) is not None}
        if not emo:
            continue
        cons: dict[str, Any] = {
            "op": "merge",
            "path": f"characters/{cid}/core/emotionalState",
            "value": emo,
        }
        if note := ce.get("note"):
            cons["note"] = note
        out.append(cons)

    for rd in exit_state.get("relationshipDeltas") or []:
        if not isinstance(rd, dict):
            continue
        rid = rd.get("relationshipId")
        if not rid or rid not in valid_relationship_ids:
            continue
        metrics = {
            k: rd[k] for k in _RELATIONSHIP_METRIC_FIELDS
            if rd.get(k) is not None and rd.get(k) != 0
        }
        if not metrics:
            continue
        cons = {
            "op": "relation_update",
            "path": f"relationships/{rid}",
            "value": metrics,
        }
        if note := rd.get("note"):
            cons["note"] = note
        out.append(cons)

    return out


def _default_scene_id(chapter_id: str, beat_index: int) -> str:
    short = chapter_id[3:] if chapter_id.startswith("ch-") else chapter_id
    return f"scene-{short}-{int(beat_index):02d}"


def _to_markdown(draft: dict[str, Any]) -> str:
    """SceneDraft JSON → frontmatter + body markdown（与 example 一致）。"""
    body = draft.get("body", "")
    meta = {k: v for k, v in draft.items() if k != "body"}
    fm = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False).rstrip()
    return f"---\n{fm}\n---\n\n{body}\n"
