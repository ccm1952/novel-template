# 该文件由 Cursor 自动生成
"""StyleCuratorAgent。StoryBrief + 可用风格扩展 → StyleProfile。"""
from __future__ import annotations

import json
import uuid
from typing import Any

from ._base import BaseAgent


class StyleCuratorAgent(BaseAgent):
    agent_id = "style-curator"
    stage_id = "preparation"
    tier = "small"
    purpose = "style-curator"
    schema_name = "StyleProfile"
    prompt_template_path = "prompts/style-curator.system.md"
    response_kind = "json_object"

    def template_vars(self) -> dict[str, Any]:
        base = super().template_vars()
        base["storyBrief"] = json.dumps(self.ctx.extra.get("storyBrief", {}), ensure_ascii=False, indent=2)
        ext_list = self.ctx.project.enabled_extensions
        style_exts = [e for e in ext_list if e.startswith("ext.style.")]
        base["availableStyleExtensions"] = ", ".join(style_exts) or "（无）"
        return base

    def build_user_message(self) -> str:
        return "请输出 StyleProfile JSON。"

    def post_process(self, payload: dict[str, Any]) -> dict[str, Any]:
        payload = super().post_process(payload)
        if "id" not in payload:
            payload["id"] = f"style-{uuid.uuid4().hex[:12]}"
        return payload
