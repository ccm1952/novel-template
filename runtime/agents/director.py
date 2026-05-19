# 该文件由 Cursor 自动生成
"""Director Agent — Stage 5 qa 阶段的 LLM 仲裁覆写器（可选）。

设计取舍：
- 程序化判官（runtime/stages/qa.py 的 _apply_*=False 路径）已经能产出合格的
  GateDecision；
- LLM Director 的价值在于：
  1) 把"为什么不过"用人话说清楚（覆写 retryHint）；
  2) 在多次同样问题重复出现时主动建议 escalate_to_hitl；
  3) 给 narrativeReason 文本（rubric 提到，但 schema 没专门字段，写到 notes）。

我们的 LLM Director **只允许覆写以下字段**：
  - retryHint
  - nextAction（且限制在 spec 提到的 5 个枚举值内）
  - forceHumanIfFailAgain
  - notes（附加 narrativeReason，不删原 notes）

`pass` / `score` / `issues` / `criticalCount` 等数值字段**不允许 LLM 改写**——
那些是程序化算出来的客观数据，LLM 篡改是有害的。
"""
from __future__ import annotations

import json
from typing import Any

from ._base import BaseAgent

_ALLOWED_NEXT_ACTIONS = {
    "proceed", "retry_same_stage", "rerun_previous_stage",
    "escalate_to_hitl", "abort",
}


class DirectorAgent(BaseAgent):
    """专门用于 qa 阶段的 LLM 仲裁器。

    输入（通过 ctx.extra 传入）：
      - draftGate:   程序化生成的 GateDecision 草稿（含 score / issues / counts）
      - rubricId:    "final-qa"
      - rubricNotes: 中文描述 + 8 个维度名（让 LLM 不脱离 rubric）
      - chapterCount

    输出契约：只输出 GateDecision 覆写字段，schema 见 build_system_message。
    """

    agent_id = "director"
    stage_id = "qa"
    tier = "large"
    purpose = "director"
    schema_name = None  # 自定义输出 schema
    prompt_template_path = "prompts/director.system.md"
    response_kind = "json_object"
    max_output_tokens = 4096

    def template_vars(self) -> dict[str, Any]:
        base = super().template_vars()
        ex = self.ctx.extra
        gate = ex.get("draftGate") or {}
        base["stage"] = "qa"
        base["artifact"] = "全文终审产物（每章 ai-validation + 跨章 skill 报告）"
        base["retryCount"] = gate.get("retryCount", 0)
        base["maxRetries"] = gate.get("maxRetries", 1)
        base["rubric"] = ex.get("rubricNotes", "rubric=final-qa")
        # issues / previousDecisions 数据量太大，统一在 system 里附带；这里给摘要
        base["issues"] = (
            f"critical={gate.get('criticalCount', 0)} "
            f"must={gate.get('mustCount', 0)} "
            f"should={gate.get('shouldCount', 0)} "
            f"nice={gate.get('niceCount', 0)}"
        )
        base["previousDecisions"] = ex.get("previousDecisionsSummary", "无")
        return base

    def build_system_message(self) -> str:
        base_text = ""
        if self.prompt_template_path:
            p = self.ctx.global_config.spec_dir / self.prompt_template_path
            base_text = self.render_template(p.read_text(encoding="utf-8"))

        gate = self.ctx.extra.get("draftGate") or {}
        score = gate.get("score") or {}

        directive = (
            "\n\n# 本次 qa 终审输入（程序化判官已算好的草稿）\n\n"
            "```json\n"
            + json.dumps({
                "pass": gate.get("pass"),
                "score": score,
                "criticalCount": gate.get("criticalCount", 0),
                "mustCount": gate.get("mustCount", 0),
                "shouldCount": gate.get("shouldCount", 0),
                "niceCount": gate.get("niceCount", 0),
                "issuesSample": [
                    {
                        "severity": i.get("severity"), "category": i.get("category"),
                        "ruleId": i.get("ruleId"), "message": (i.get("message") or "")[:200],
                        "ref": (i.get("location") or {}).get("ref"),
                    }
                    for i in (gate.get("issues") or [])[:30]
                ],
                "notes": gate.get("notes"),
            }, ensure_ascii=False, indent=2)
            + "\n```\n\n"
            "# 你只能覆写以下字段\n\n"
            "**绝对不要**篡改 score / criticalCount / pass / issues —— 它们是程序化"
            "算出来的客观数据；你的任务是给出更具体的中文 `retryHint` / `nextAction` "
            "/ `narrativeReason`。\n\n"
            "# 输出 JSON（严格契约）\n\n"
            "```json\n"
            "{\n"
            "  \"nextAction\": \"proceed | retry_same_stage | rerun_previous_stage | escalate_to_hitl | abort\",\n"
            "  \"retryHint\": \"中文，最多 1200 字，可执行的下一步建议\",\n"
            "  \"forceHumanIfFailAgain\": true | false,\n"
            "  \"narrativeReason\": \"中文综合点评 200-500 字\"\n"
            "}\n"
            "```\n\n"
            "判定原则：\n"
            "1. **0 critical 容忍**：critical > 0 时 nextAction 不允许 proceed；\n"
            "2. retryCount ≥ maxRetries 时不再 retry_same_stage，改 escalate_to_hitl；\n"
            "3. 结局 / 关键节点未完成 → escalate_to_hitl（不要让 LLM 重跑 mask 这个问题）；\n"
            "4. pass=true 时只给 narrativeReason（祝贺 / 风格亮点），retryHint 留空字符串。\n\n"
            "**只输出一个 JSON 对象**。不要任何前后文字 / 注释 / 围栏。"
        )
        return base_text + directive

    def build_user_message(self) -> str:
        return "请按上述契约输出 GateDecision 的覆写字段。"

    def post_process(self, payload: dict[str, Any]) -> dict[str, Any]:
        """限制 LLM 只能覆写允许的字段，且做基础合法性检查。"""
        out: dict[str, Any] = {}
        # nextAction
        na = payload.get("nextAction")
        if isinstance(na, str) and na in _ALLOWED_NEXT_ACTIONS:
            out["nextAction"] = na
        # retryHint
        rh = payload.get("retryHint")
        if isinstance(rh, str):
            out["retryHint"] = rh[:2048]
        # forceHumanIfFailAgain
        if isinstance(payload.get("forceHumanIfFailAgain"), bool):
            out["forceHumanIfFailAgain"] = payload["forceHumanIfFailAgain"]
        # narrativeReason
        nr = payload.get("narrativeReason")
        if isinstance(nr, str):
            out["narrativeReason"] = nr[:1024]
        return out

    def validate_payload(self, payload: dict[str, Any]) -> None:
        # 极简：要求至少给出 nextAction 或 retryHint 之一
        if not payload.get("nextAction") and not payload.get("retryHint"):
            from ..errors import LLMSchemaError
            raise LLMSchemaError(
                "Director 输出至少要包含 nextAction 或 retryHint。",
                validation_errors=["empty director response"],
            )
