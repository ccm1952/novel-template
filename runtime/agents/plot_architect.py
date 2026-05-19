# 该文件由 Cursor 自动生成
"""PlotArchitectAgent。StoryBrief + WorldSetting + Character[] + Relationship[] → StoryOutline。"""
from __future__ import annotations

import json
import uuid
from typing import Any

from ._base import BaseAgent


class PlotArchitectAgent(BaseAgent):
    agent_id = "plot-architect"
    stage_id = "preparation"
    tier = "large"
    purpose = "plot-architect"
    schema_name = "StoryOutline"
    prompt_template_path = "prompts/plot-architect.system.md"
    response_kind = "json_object"

    def template_vars(self) -> dict[str, Any]:
        base = super().template_vars()
        base["storyBrief"] = json.dumps(self.ctx.extra.get("storyBrief", {}), ensure_ascii=False, indent=2)
        base["worldSetting"] = json.dumps(self.ctx.extra.get("worldSetting", {}), ensure_ascii=False, indent=2)
        base["characters"] = json.dumps(self.ctx.extra.get("characters", []), ensure_ascii=False, indent=2)
        base["relationships"] = json.dumps(self.ctx.extra.get("relationships", []), ensure_ascii=False, indent=2)
        return base

    def build_user_message(self) -> str:
        return "请输出 StoryOutline JSON，严格符合 schemas/StoryOutline.schema.json。"

    def post_process(self, payload: dict[str, Any]) -> dict[str, Any]:
        payload = super().post_process(payload)
        if "id" not in payload:
            payload["id"] = f"outline-{uuid.uuid4().hex[:12]}"
        return payload
