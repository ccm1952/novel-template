# 该文件由 Cursor 自动生成
"""跨章一致性审计 Agent（Stage 5 qa 的 --deep 模式）。

一次 LLM 调用对整本小说做"宏观体检"，专门捕捉单章 ContinuityChecker 无法发现的
跨章问题：
- 人物在 A 章是 X 性格，到 C 章变成 Y 性格但缺过渡
- 物品 / 知识 / 关系跨章后断裂
- 伏笔在 A 章埋下，结尾未回收
- 主题表达在某章突然消失

不输出 score，只输出 issues[]（合并到 qa 的 issues 列表后，由程序化判官打分）。
"""
from __future__ import annotations

import json
import uuid
from typing import Any

from ._base import BaseAgent


class CrossChapterAuditorAgent(BaseAgent):
    """跨章一致性审计（深度模式）。

    输入（ctx.extra）：
      - chapterDigests:  list[dict]，每章一个摘要（id / title / summary / wordCount / 关键场景片段）
      - outlineDigest:   dict，包含 ending / acceptableOpenHooks / 主要 nodes
      - characterDigests: list[dict]，每个主角 id / name / arc.stages / goals

    产出：{"issues": [...]}，每个 issue 至少含 severity / category / ruleId / message / location.ref
    """

    agent_id = "cross-chapter-auditor"
    stage_id = "qa"
    tier = "large"
    purpose = "cross-chapter-auditor"
    schema_name = None  # 自定义输出
    prompt_template_path = None  # 不复用 spec 模板（spec 里也没现成的全文模板）
    response_kind = "json_object"
    max_output_tokens = 8192

    def template_vars(self) -> dict[str, Any]:
        return super().template_vars()

    def build_system_message(self) -> str:
        ex = self.ctx.extra
        directive = (
            "# 角色\n\n"
            "你是「全文一致性审计员」。你的任务**不是**审单个场景，而是把整本小说当作一个"
            "整体来体检：跨章是否能续上？人物 / 物品 / 知识 / 关系是否前后吻合？\n\n"
            "# 输入（已为你裁剪好）\n\n"
            "## 章节摘要\n\n```json\n"
            + json.dumps(ex.get("chapterDigests", []), ensure_ascii=False, indent=2)[:8000]
            + "\n```\n\n"
            "## Outline 摘要（ending + acceptableOpenHooks）\n\n```json\n"
            + json.dumps(ex.get("outlineDigest", {}), ensure_ascii=False, indent=2)[:3000]
            + "\n```\n\n"
            "## 主要角色摘要\n\n```json\n"
            + json.dumps(ex.get("characterDigests", []), ensure_ascii=False, indent=2)[:3000]
            + "\n```\n\n"
            "# 任务\n\n"
            "**仅**报告下列类型的 **跨章** 问题：\n"
            "1. 人物在不同章出现矛盾的性格 / 价值观 / 知识，且中间没有交代过渡；\n"
            "2. 物品 / 关系 / 身份在 A 章建立，到 B 章被忽略或矛盾；\n"
            "3. 伏笔在前章埋下，**到结尾未回收**（且不在 outline.acceptableOpenHooks 里）；\n"
            "4. 结局与 outline.ending.characterEndStates 描述不符；\n"
            "5. 主题表达在某章突然空白或转向，且没有铺垫。\n\n"
            "**严禁**报告：\n"
            "- 单场景内的对白 / 风格 / 节奏问题（StyleAuditor 已经管）；\n"
            "- 单章内的事实穿帮（ContinuityChecker 已经管）；\n"
            "- 无确凿证据的「可能」「也许」类怀疑——要么明确指认章节对照，要么不报。\n\n"
            "# 输出契约\n\n"
            "```json\n"
            "{\n"
            "  \"issues\": [\n"
            "    {\n"
            "      \"severity\": \"critical | must | should | nice\",\n"
            "      \"category\": \"fact | character_voice | relationship | foreshadow | theme | other\",\n"
            "      \"ruleId\": \"Q-CROSS-XX\",\n"
            "      \"message\": \"中文描述。**必须**指明涉及的章节，如『ch-ep01 vs ch-ep03』。\",\n"
            "      \"suggestion\": \"中文，可执行（具体到改哪章哪段）\",\n"
            "      \"location\": {\"type\": \"global\", \"ref\": \"cross:<chN>-vs-<chM>\"}\n"
            "    }\n"
            "  ]\n"
            "}\n"
            "```\n\n"
            "# 自检\n\n"
            "1. 每条 issue 的 message 是否点名了至少 2 个章节 ID？没有 → 删除（说明不是跨章问题）。\n"
            "2. 没有跨章问题 → 直接输出 `{\"issues\": []}`，不要凑数。\n"
            "3. 不输出任何前后文字 / 注释 / 围栏。"
        )
        return directive

    def build_user_message(self) -> str:
        return "请按上述契约审视全文，输出跨章问题清单。"

    def post_process(self, payload: dict[str, Any]) -> dict[str, Any]:
        raw = payload.get("issues") or []
        kept: list[dict[str, Any]] = []
        for iss in raw:
            if not isinstance(iss, dict):
                continue
            iss["id"] = f"iss-{uuid.uuid4().hex[:12]}"
            iss.setdefault("severity", "should")
            iss.setdefault("category", "other")
            iss.setdefault("ruleId", "Q-CROSS-01")
            iss.setdefault("createdBy", self.agent_id)
            loc = iss.get("location") or {}
            loc.setdefault("type", "global")
            loc.setdefault("ref", "cross:unknown")
            iss["location"] = loc
            kept.append(iss)
        return {"issues": kept}

    def validate_payload(self, payload: dict[str, Any]) -> None:
        # 极简：issues 字段必须是 list（可空）
        if not isinstance(payload.get("issues"), list):
            from ..errors import LLMSchemaError
            raise LLMSchemaError(
                "deep audit 输出必须包含 issues 数组。",
                validation_errors=["missing issues[]"],
            )
