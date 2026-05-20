# 该文件由 Cursor 自动生成
"""Stage 1: Preparation。

依次跑：WorldBuilder → CharacterDesigner → PlotArchitect → StyleCurator。
各 Agent 间通过 AgentContext.extra 共享中间产物。

落盘：
- bible/world.json
- bible/characters/<id>.json
- bible/relationships/<id>.json   ← 简化：单文件 relationships.json
- bible/outline.json
- bible/style.json

事件：
- 每完成一个产物追加一条 bible_revision
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..agents import AgentContext
from ..agents._base import write_json
from ..agents.character_designer import CharacterDesignerAgent
from ..agents.plot_architect import PlotArchitectAgent
from ..agents.style_curator import StyleCuratorAgent
from ..agents.world_builder import WorldBuilderAgent
from ..config import GlobalConfig, ProjectConfig
from ..errors import StageError
from ..events import append_event
from ..llm import LLMClient


def run(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    llm: LLMClient,
    skip_steps: list[str] | None = None,
) -> dict[str, Any]:
    """跑完 Stage 1。返回所有产物的 dict。"""
    skip = set(skip_steps or [])
    brief = _load_brief(project)

    # 1) World
    if "world" in skip:
        world = _load_json(project.project_root / "bible" / "world.json", "world")
    else:
        ctx = AgentContext(project=project, global_config=global_config, llm=llm,
                           extra={"storyBrief": brief})
        world = WorldBuilderAgent(ctx).run().payload
        write_json(project.project_root / "bible" / "world.json", world)
        append_event(project.project_root, kind="bible_revision", project_id=project.id,
                     summary="Preparation：生成 WorldSetting",
                     story_time="INIT",
                     source_refs={"agentId": "world-builder", "stageId": "preparation"},
                     tags=["bible", "world"])

    # 2) Characters + Relationships
    if "characters" in skip:
        characters = _load_characters(project)
        relationships = _load_relationships(project)
    else:
        ctx = AgentContext(project=project, global_config=global_config, llm=llm,
                           extra={"storyBrief": brief, "worldSetting": world})
        char_result = CharacterDesignerAgent(ctx).run().payload
        characters = char_result.get("characters", [])
        relationships = char_result.get("relationships", [])

        # 逐项校验后落盘
        char_dir = project.project_root / "bible" / "characters"
        char_dir.mkdir(parents=True, exist_ok=True)
        for c in characters:
            errs = _safe_validate(c, "Character", global_config)
            if errs:
                raise StageError(
                    f"Character {c.get('id')} 不符合 schema：{errs[:3]}（…）"
                )
            write_json(char_dir / f"{c['id']}.json", c)

        # 关系：MVP 用单文件 relationships.json（不强制目录式）
        rel_path = project.project_root / "bible" / "relationships.json"
        for r in relationships:
            errs = _safe_validate(r, "Relationship", global_config)
            if errs:
                raise StageError(
                    f"Relationship {r.get('id')} 不符合 schema：{errs[:3]}（…）"
                )
        write_json(rel_path, {"items": relationships})

        # A 路径根治：每个角色 append 一条 character_introduced，把 core+modules 物化进 snapshot。
        # 仅在真正跑了 CharacterDesigner 的分支发（skip 分支不发，避免重复）。
        # 重跑 prepare 时 LLM 会生成新 ID 的角色，事件会再 append 一组（append-only 合规）。
        for c in characters:
            cid = c["id"]
            append_event(
                project.project_root,
                kind="character_introduced",
                project_id=project.id,
                summary=f"角色 `{c.get('name', cid)}` 入场（{cid}）。",
                story_time="INIT",
                consequences=[{
                    "op": "merge",
                    "path": f"characters/{cid}",
                    "value": {
                        "id": cid,
                        "name": c.get("name", cid),
                        "core": c.get("core") or {},
                        "modules": c.get("modules") or {},
                        "tags": c.get("tags") or [],
                    },
                }],
                source_refs={
                    "characterId": cid,
                    "agentId": "character-designer",
                    "stageId": "preparation",
                },
                participants=[cid],
                tags=["character_introduced", "bible"],
            )

        append_event(project.project_root, kind="bible_revision", project_id=project.id,
                     summary=f"Preparation：生成 {len(characters)} 位角色 + {len(relationships)} 条关系",
                     story_time="INIT",
                     source_refs={"agentId": "character-designer", "stageId": "preparation"},
                     tags=["bible", "characters"])

    # 3) Outline
    if "outline" in skip:
        outline = _load_json(project.project_root / "bible" / "outline.json", "outline")
    else:
        ctx = AgentContext(project=project, global_config=global_config, llm=llm,
                           extra={
                               "storyBrief": brief,
                               "worldSetting": world,
                               "characters": characters,
                               "relationships": relationships,
                           })
        outline = PlotArchitectAgent(ctx).run().payload
        write_json(project.project_root / "bible" / "outline.json", outline)
        append_event(project.project_root, kind="bible_revision", project_id=project.id,
                     summary=f"Preparation：生成 StoryOutline（{len(outline.get('nodes', []))} 节点）",
                     story_time="INIT",
                     source_refs={"agentId": "plot-architect", "stageId": "preparation"},
                     tags=["bible", "outline"])

    # 4) Style
    if "style" in skip:
        style = _load_json(project.project_root / "bible" / "style.json", "style")
    else:
        ctx = AgentContext(project=project, global_config=global_config, llm=llm,
                           extra={"storyBrief": brief})
        style = StyleCuratorAgent(ctx).run().payload
        write_json(project.project_root / "bible" / "style.json", style)
        append_event(project.project_root, kind="bible_revision", project_id=project.id,
                     summary=f"Preparation：生成 StyleProfile（底层 {style.get('extensionRef', '')}）",
                     story_time="INIT",
                     source_refs={"agentId": "style-curator", "stageId": "preparation"},
                     tags=["bible", "style"])

    return {
        "world": world,
        "characters": characters,
        "relationships": relationships,
        "outline": outline,
        "style": style,
    }


# ─── helpers ─────────────────────────────────────────────────


def _load_brief(project: ProjectConfig) -> dict[str, Any]:
    p = project.project_root / "bible" / "story-brief.json"
    if not p.exists():
        raise StageError("缺少 bible/story-brief.json，请先跑 novel-cli intake。")
    return json.loads(p.read_text(encoding="utf-8"))


def _load_json(path: Path, name: str) -> dict[str, Any]:
    if not path.exists():
        raise StageError(f"--skip 指定跳过 {name}，但 {path} 不存在。")
    return json.loads(path.read_text(encoding="utf-8"))


def _load_characters(project: ProjectConfig) -> list[dict[str, Any]]:
    char_dir = project.project_root / "bible" / "characters"
    if not char_dir.exists():
        return []
    items = []
    for f in sorted(char_dir.glob("*.json")):
        items.append(json.loads(f.read_text(encoding="utf-8")))
    return items


def _load_relationships(project: ProjectConfig) -> list[dict[str, Any]]:
    p = project.project_root / "bible" / "relationships.json"
    if not p.exists():
        return []
    raw = json.loads(p.read_text(encoding="utf-8"))
    return raw.get("items", [])


def _safe_validate(payload: dict[str, Any], schema_name: str, gc: GlobalConfig) -> list[str]:
    from ..validators import validate_against
    return validate_against(payload, schema_name, gc.schemas_dir)
