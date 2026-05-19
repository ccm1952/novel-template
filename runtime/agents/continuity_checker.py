# 该文件由 Cursor 自动生成
"""ContinuityCheckerAgent。

对单个 SceneDraft 跑硬规则一致性扫描，输出 issues[]。
"""
from __future__ import annotations

import json
import uuid
from typing import Any

from ..errors import LLMSchemaError
from ..validators import validate_against
from ._base import BaseAgent


class ContinuityCheckerAgent(BaseAgent):
    agent_id = "continuity-checker"
    stage_id = "ai-validation"
    tier = "small"
    purpose = "continuity-checker"
    schema_name = None  # 输出 { issues: Issue[] }
    prompt_template_path = "prompts/continuity-checker.system.md"
    response_kind = "json_object"
    max_output_tokens = 4096

    def template_vars(self) -> dict[str, Any]:
        base = super().template_vars()
        ex = self.ctx.extra
        base["mode"] = ex.get("mode", "scene")
        base["sceneDraft"] = json.dumps(ex.get("sceneDraft", {}), ensure_ascii=False, indent=2)
        base["manuscript"] = ex.get("manuscript", "（mode=scene 时不适用）")
        base["worldSnapshot"] = json.dumps(ex.get("worldSnapshot", {}), ensure_ascii=False, indent=2)
        base["characters"] = json.dumps(ex.get("characters", []), ensure_ascii=False, indent=2)
        base["relationships"] = json.dumps(ex.get("relationships", []), ensure_ascii=False, indent=2)
        base["eventsRecent"] = json.dumps(ex.get("eventsRecent", []), ensure_ascii=False, indent=2)
        return base

    def build_system_message(self) -> str:
        text = ""
        if self.prompt_template_path:
            path = self.ctx.global_config.spec_dir / self.prompt_template_path
            text = self.render_template(path.read_text(encoding="utf-8"))

        issue_schema = self._read_schema("Issue")
        directive = (
            "\n\n# 严格 JSON 输出契约\n\n"
            "输出对象包装：`{ \"issues\": [Issue, ...] }`。issues 可为空数组（= 本场景无问题）。\n"
            "每个 Issue 严格符合 Issue.schema.json：\n\n"
            "- 必填字段：`id`、`severity`、`category`、`ruleId`、`message`；\n"
            "- `id` 模式：`^iss-[a-zA-Z0-9_-]{1,64}$`；\n"
            "- `severity` ∈ critical / must / should / nice / info；\n"
            "- `category` 仅用 enum 中声明的值；\n"
            "- `ruleId` 用 R-FACT-01 / R-TIME-01 / R-PRESENCE-01 / R-REL-01 / R-GOAL-01 / R-AGE-01 等硬规则 ID；\n"
            "- 顶层无 `projectId` 字段（与 Character 不同），不要补。\n\n"
            "## Issue.schema.json\n\n"
            "```json\n" + json.dumps(issue_schema, ensure_ascii=False, indent=2) + "\n```\n\n"
            "# ⚠️ 关键：Issue 只用于「真正的违规」\n\n"
            "Issue 的语义是：**当前文本中真实存在的、违反某条规则的具体问题**。\n"
            "**严禁**把「我跑了什么检查」「检查结果是 OK」「与设定一致」「无问题」这一类\n"
            "「检查清单」当成 Issue 输出。规则未发现违反 → **不输出**该规则的 Issue，**不是**输出一条 severity=info 的「无问题」记录。\n\n"
            "## 反例（绝对禁止）\n\n"
            "```json\n"
            "{\n"
            '  \"severity\": \"critical\", \"category\": \"fact\", \"ruleId\": \"R-FACT-01\",\n'
            '  \"message\": \"陈宇自称广播站站长，与角色设定一致。无事实冲突。\"\n'
            "}\n"
            "```\n"
            "**↑ 这是非法输出。**「无事实冲突 / 一致 / 符合 / 无问题」等措辞出现在 message 中即视为非法 Issue，必须删掉。\n\n"
            "## 正例（允许）\n\n"
            "```json\n"
            "{\n"
            '  \"severity\": \"must\", \"category\": \"fact\", \"ruleId\": \"R-FACT-01\",\n'
            '  \"message\": \"林晓自称『刚转学来的这半个月』，但从开学日 2010-09-01 到本场景 2010-09-18 仅 17 天，与「半个月（15 天）」不符。\",\n'
            '  \"suggestion\": \"改为『两周』或『十几天』。\",\n'
            '  \"evidence\": [{\"kind\": \"event\", \"ref\": \"<上次时间事件 ID>\"}]\n'
            "}\n"
            "```\n\n"
            "## 自检（输出前自问）\n\n"
            "1. 这条 Issue 的 `message` 是否在描述一个**具体的、与规则冲突的事实**？若不是 → 删掉。\n"
            "2. 若本场景对所有规则都未发现违反 → 直接输出 `{\"issues\": []}`，**不要**为「我都检查了」凑数。\n"
            "3. critical / must 必须有 `evidence`（具体冲突来源 ID 或 snapshot 路径），否则降级为 should 或删除。\n\n"
            "# 输出方式\n\n"
            "**只输出一个 JSON 对象** `{\"issues\": [...]}`。不要任何前后文字 / 注释 / 围栏。"
        )
        return (text + directive).strip()

    def _read_schema(self, name: str) -> dict[str, Any]:
        p = self.ctx.global_config.schemas_dir / f"{name}.schema.json"
        return json.loads(p.read_text(encoding="utf-8"))

    def build_user_message(self) -> str:
        return "请输出该场景的 { issues: Issue[] }。若无问题，issues 为空数组。"

    # 出现以下措辞视为「检查清单」式假阳性，直接丢弃。
    # 取的是「肯定文本一致 / 无违规」的语义，不会误伤真实违规描述。
    _FALSE_POSITIVE_PATTERNS = [
        "无事实冲突", "无问题", "无违反", "无冲突", "无角色冲突",
        "符合角色目标", "符合当前阶段", "时间单调递增", "与文本一致",
        "符合青少年特征", "符合中年特征", "与角色设定一致",
    ]

    def _is_false_positive(self, issue: dict[str, Any]) -> bool:
        msg = (issue.get("message") or "")
        for kw in self._FALSE_POSITIVE_PATTERNS:
            if kw in msg:
                return True
        return False

    def post_process(self, payload: dict[str, Any]) -> dict[str, Any]:
        raw_issues = payload.get("issues") or []
        kept: list[dict[str, Any]] = []
        dropped: list[str] = []
        for iss in raw_issues:
            iss.pop("projectId", None)
            self.apply_envelope(iss, "Issue")  # Issue 顶层有 createdAt 无 projectId
            iss.setdefault("createdBy", self.agent_id)
            # **强制覆写** id：LLM 自填占位 id 会跨场景碰撞，导致 issuesAtRound / linkedIssueIds 重复引用。
            iss["id"] = f"iss-{uuid.uuid4().hex[:12]}"
            if self._is_false_positive(iss):
                dropped.append(iss.get("id", "?"))
                continue
            kept.append(iss)
        if dropped:
            # 仅在控制台/trace 留痕，不抛错；让上层观察被过滤的情况。
            import logging
            logging.getLogger("novel-cli").info(
                "ContinuityChecker 丢弃 %d 条假阳性 Issue（自证『无问题』类）: %s",
                len(dropped), dropped,
            )
        return {"issues": kept}

    def validate_payload(self, payload: dict[str, Any]) -> None:
        sd = self.ctx.global_config.schemas_dir
        issues = payload.get("issues") or []
        if not isinstance(issues, list):
            raise LLMSchemaError("issues 必须是数组。", validation_errors=["issues: not array"])
        all_errors: list[str] = []
        for i, iss in enumerate(issues):
            errs = validate_against(iss, "Issue", sd)
            for e in errs:
                all_errors.append(f"issues[{i}]({iss.get('id','?')}).{e}")
        if all_errors:
            raise LLMSchemaError(
                f"issues 不符合 schema：{len(all_errors)} 处。",
                validation_errors=all_errors,
            )
