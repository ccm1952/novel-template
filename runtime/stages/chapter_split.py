# 该文件由 Cursor 自动生成
"""Stage 1.5: Chapter Split。

输入：bible/outline.json + bible/characters/*.json + bible/relationships.json + bible/world.json
输出：chapters/chapters.json（裸数组 Chapter[]）
事件：bible_revision（kind 暂复用，Phase 2 后续可改为 chapter_split_completed）
"""
from __future__ import annotations

import json
from typing import Any

from ..agents import AgentContext
from ..agents.chapter_splitter import ChapterSplitterAgent
from ..config import GlobalConfig, ProjectConfig
from ..errors import StageError
from ..events import append_event
from ..llm import LLMClient


def run(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    llm: LLMClient,
    force: bool = False,
    author_only: bool = False,
) -> list[dict[str, Any]]:
    out_path = project.project_root / "chapters" / "chapters.json"
    mode = (project.runtime_options or {}).get("authoringMode", "ai_assisted")
    if author_only or mode == "author_driven":
        return _run_author_validate(
            project=project,
            global_config=global_config,
            out_path=out_path,
        )

    if out_path.exists() and not force:
        raise StageError(
            f"{out_path} 已存在。用 --force 覆盖，或先备份 / 删除该文件再跑。"
        )

    bible = project.project_root / "bible"
    outline_p = bible / "outline.json"
    world_p = bible / "world.json"
    rels_p = bible / "relationships.json"
    chars_dir = bible / "characters"
    brief_p = bible / "story-brief.json"
    for p, name in [(outline_p, "outline"), (world_p, "world"), (chars_dir, "characters/")]:
        if not p.exists():
            raise StageError(f"缺少 bible/{name}，请先跑 novel-cli prepare。")

    outline = json.loads(outline_p.read_text(encoding="utf-8"))
    world = json.loads(world_p.read_text(encoding="utf-8"))
    rels = json.loads(rels_p.read_text(encoding="utf-8")).get("items", []) if rels_p.exists() else []
    chars = [
        json.loads(f.read_text(encoding="utf-8"))
        for f in sorted(chars_dir.glob("*.json"))
    ]
    brief = json.loads(brief_p.read_text(encoding="utf-8")) if brief_p.exists() else {}

    constraints = brief.get("constraints", {})
    min_chapters = constraints.get("minChapters", 3)
    max_chapters = constraints.get("maxChapters", 6)

    ctx = AgentContext(
        project=project, global_config=global_config, llm=llm,
        extra={
            "storyOutline": outline,
            "characters": chars,
            "relationships": rels,
            "worldSetting": world,
            "targetWords": brief.get("targetWords", 7000),
            "minChapters": min_chapters,
            "maxChapters": max_chapters,
        },
    )
    payload = ChapterSplitterAgent(ctx).run().payload
    chapters = payload["chapters"]

    # 落盘裸数组（与 example 一致）
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(chapters, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    append_event(
        project.project_root,
        kind="bible_revision",
        project_id=project.id,
        summary=f"ChapterSplit：拆出 {len(chapters)} 章",
        story_time="INIT",
        source_refs={"agentId": "chapter-splitter", "stageId": "chapter-split"},
        tags=["chapters", "split"],
    )
    return chapters


def _run_author_validate(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    out_path,
) -> list[dict[str, Any]]:
    """作者驱动：不调用 LLM，仅校验已有 chapters/chapters.json。"""
    from .chapter_validate import run_validate

    if not out_path.exists():
        raise StageError(
            "author_driven 模式需要已有 chapters/chapters.json。"
            "请手写章表或运行：novel-cli import-brief " + project.id
        )
    run_validate(project=project, schemas_dir=global_config.schemas_dir)
    chapters = json.loads(out_path.read_text(encoding="utf-8"))
    append_event(
        project.project_root,
        kind="bible_revision",
        project_id=project.id,
        summary=f"ChapterValidate：校验通过 {len(chapters)} 章（author_driven）",
        story_time="INIT",
        source_refs={"agentId": "chapter-validate", "stageId": "chapter-split"},
        tags=["chapters", "validate"],
    )
    return chapters
