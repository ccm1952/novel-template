# 该文件由 Cursor 自动生成
"""Stage 0: Intake。

自由文本 → StoryBrief，落盘到 bible/story-brief.json + state/events.jsonl。
"""
from __future__ import annotations

import json
from typing import Any

from ..agents import AgentContext
from ..agents._base import write_json
from ..agents.intake import IntakeAgent
from ..config import GlobalConfig, ProjectConfig
from ..events import append_event
from ..llm import LLMClient


def run(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    llm: LLMClient,
    raw_input: str,
) -> dict[str, Any]:
    """运行 Intake Stage。返回 StoryBrief。"""
    ctx = AgentContext(
        project=project,
        global_config=global_config,
        llm=llm,
        extra={"rawInput": raw_input},
    )
    agent = IntakeAgent(ctx)
    result = agent.run()
    brief = result.payload

    # 落盘
    out_path = project.project_root / "bible" / "story-brief.json"
    write_json(out_path, brief)

    # 追加事件
    append_event(
        project.project_root,
        kind="bible_revision",
        project_id=project.id,
        summary=f"Intake：创建 StoryBrief（premise=「{brief.get('premise', '')[:30]}」）",
        story_time="INIT",
        consequences=[],
        source_refs={"agentId": "intake", "stageId": "intake"},
        tags=["intake", "bible"],
    )

    return brief


def load_brief(project: ProjectConfig) -> dict[str, Any]:
    p = project.project_root / "bible" / "story-brief.json"
    if not p.exists():
        from ..errors import StageError
        raise StageError("StoryBrief 不存在，请先跑 novel-cli intake。")
    return json.loads(p.read_text(encoding="utf-8"))
