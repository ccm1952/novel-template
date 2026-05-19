# 该文件由 Cursor 自动生成
"""WorldBuilderAgent。StoryBrief → WorldSetting。"""
from __future__ import annotations

import json
import uuid
from typing import Any

from ._base import BaseAgent


class WorldBuilderAgent(BaseAgent):
    agent_id = "world-builder"
    stage_id = "preparation"
    tier = "medium"
    purpose = "world-builder"
    schema_name = "WorldSetting"
    prompt_template_path = "prompts/world-builder.system.md"
    response_kind = "json_object"

    def template_vars(self) -> dict[str, Any]:
        base = super().template_vars()
        story_brief = self.ctx.extra.get("storyBrief", {})
        base["storyBrief"] = json.dumps(story_brief, ensure_ascii=False, indent=2)
        return base

    def build_user_message(self) -> str:
        return "请基于上述 StoryBrief 输出 WorldSetting JSON。"

    def post_process(self, payload: dict[str, Any]) -> dict[str, Any]:
        payload = super().post_process(payload)
        if "id" not in payload:
            payload["id"] = f"world-{uuid.uuid4().hex[:12]}"
        return payload
