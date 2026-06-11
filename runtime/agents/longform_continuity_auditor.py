# 该文件由 Cursor 自动生成
"""长篇一致性审计 Agent（qa final · 可选 LLM 补漏）。

在程序化 skill 报告基础上，仅允许追加「有章节对照证据」的跨章 issue；
不修改 score，由 qa stage 合并后重算。
"""
from __future__ import annotations

import json
from typing import Any

from ._base import BaseAgent


class LongformContinuityAuditorAgent(BaseAgent):
    agent_id = "longform-continuity-auditor"
    stage_id = "qa"
    tier = "large"
    purpose = "longform-continuity-auditor"
    schema_name = None
    prompt_template_path = ""
    response_kind = "json_object"
    max_output_tokens = 8192

    def build_system_message(self) -> str:
        return (
            "你是「长篇一致性审计 Agent」（longform-continuity-auditor）。\n"
            "程序化 skill 已跑完；你只允许**追加**程序化未覆盖的跨章问题。\n"
            "严禁重复相同 ruleId+location；严禁输出 gateDecision 或修改分数。\n"
            "仅输出 JSON：`{\"issues\": [ ... ]}`，遵循 Issue schema（severity/category/ruleId/message/location）。\n"
            "message 必须中文，且至少点名两个章节 ID（如 ch-ep01 vs ch-ep03）。"
        )

    def build_user_message(self) -> str:
        ex = self.ctx.extra
        return (
            "请基于下方程序化 skill 报告，仅补充程序化未覆盖的跨章问题。\n"
            "不要重复已有 ruleId+location；不要修改 score。\n\n"
            f"mode: final\n"
            f"lengthCategory: {ex.get('lengthCategory', '')}\n\n"
            "## 程序化 skill 报告\n\n```json\n"
            + json.dumps(ex.get("skillReports") or {}, ensure_ascii=False, indent=2)[:12000]
            + "\n```\n\n"
            "## 章节索引\n\n```json\n"
            + json.dumps(ex.get("chapterIndex") or [], ensure_ascii=False, indent=2)[:4000]
            + "\n```\n"
        )

    def post_process(self, payload: dict[str, Any], raw: str) -> dict[str, Any]:
        issues = payload.get("issues") or []
        cleaned: list[dict[str, Any]] = []
        for iss in issues:
            if not isinstance(iss, dict):
                continue
            msg = iss.get("message") or ""
            ref = (iss.get("location") or {}).get("ref") or ""
            if not msg or not ref:
                continue
            if iss.get("severity") not in ("critical", "must", "should"):
                iss = dict(iss)
                iss["severity"] = "should"
            cleaned.append(iss)
        return {"issues": cleaned[:32]}
