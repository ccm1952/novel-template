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
from ..events import append_event, materialize_current_snapshot
from ..llm import LLMClient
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

    snapshot = materialize_current_snapshot(project.project_root)

    drafts_dir = project.project_root / "drafts" / chapter_id
    drafts_dir.mkdir(parents=True, exist_ok=True)

    written: list[dict[str, Any]] = []
    for beat in beats:
        scene_id_default = _default_scene_id(chapter_id, beat.get("index", 1))
        out_json = drafts_dir / f"{scene_id_default}.json"
        out_md = drafts_dir / f"{scene_id_default}.draft.md"
        if out_json.exists() and not force:
            # 已写过的场景：复用磁盘版本，避免重新计费。
            written.append(json.loads(out_json.read_text(encoding="utf-8")))
            continue

        # 只挑本 beat 的在场角色给 SceneWriter（控制 prompt 体积）
        beat_pids = set(beat.get("participantIds", []))
        beat_chars = [c for c in relevant_chars if c.get("id") in beat_pids]

        ctx = AgentContext(
            project=project, global_config=global_config, llm=llm,
            extra={
                "beat": beat,
                "worldSnapshot": snapshot,
                "worldSetting": world_setting,
                "styleProfile": style,
                "relevantCharacters": beat_chars,
                "styleExamples": [],  # MVP：暂不接 retrieve_style_examples
            },
        )
        result = SceneWriterAgent(ctx).run()
        draft = result.payload

        # 写主体 JSON
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")

        # 写人读 markdown
        out_md.write_text(_to_markdown(draft), encoding="utf-8")

        append_event(
            project.project_root,
            kind="bible_revision",
            project_id=project.id,
            summary=f"Drafting：{chapter_id} / {draft.get('id')} 草稿完成（{draft.get('wordCount', 0)} 字）",
            story_time=beat.get("storyTime", "INIT"),
            source_refs={
                "agentId": "scene-writer",
                "stageId": "drafting",
                "chapterId": chapter_id,
                "beatId": beat.get("id"),
                "sceneId": draft.get("id"),
            },
            tags=["draft", chapter_id, draft.get("id", "")],
        )
        written.append(draft)

    # 状态推进：BEATS_READY → DRAFTING_DONE
    if written:
        cs.safe_set_status(project.project_root, chapter_id, "DRAFTING_DONE")

    return written


# ─── helpers ─────────────────────────────────────────────────


def _default_scene_id(chapter_id: str, beat_index: int) -> str:
    short = chapter_id[3:] if chapter_id.startswith("ch-") else chapter_id
    return f"scene-{short}-{int(beat_index):02d}"


def _to_markdown(draft: dict[str, Any]) -> str:
    """SceneDraft JSON → frontmatter + body markdown（与 example 一致）。"""
    body = draft.get("body", "")
    meta = {k: v for k, v in draft.items() if k != "body"}
    fm = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False).rstrip()
    return f"---\n{fm}\n---\n\n{body}\n"
