# 该文件由 Cursor 自动生成
"""IntakeAgent。

把用户的自由文本写作需求 → StoryBrief。
"""
from __future__ import annotations

import uuid
from typing import Any

from ._base import BaseAgent


class IntakeAgent(BaseAgent):
    agent_id = "intake"
    stage_id = "intake"
    tier = "medium"
    purpose = "intake"
    schema_name = "StoryBrief"
    prompt_template_path = "prompts/intake.system.md"
    response_kind = "json_object"

    def build_user_message(self) -> str:
        raw_input = self.ctx.extra.get("rawInput", "")
        return f"用户原始文本：\n{raw_input}"

    def template_vars(self) -> dict[str, Any]:
        base = super().template_vars()
        base["rawInput"] = self.ctx.extra.get("rawInput", "")
        return base

    def post_process(self, payload: dict[str, Any]) -> dict[str, Any]:
        payload = super().post_process(payload)
        if "id" not in payload:
            payload["id"] = f"brief-{uuid.uuid4().hex[:12]}"
        if "rawInput" not in payload and self.ctx.extra.get("rawInput"):
            payload["rawInput"] = self.ctx.extra["rawInput"][:8192]
        return payload
