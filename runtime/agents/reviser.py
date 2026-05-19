# 该文件由 Cursor 自动生成
"""ReviserAgent。

根据 RevisionBriefItem[] 对单个 SceneDraft 做修订，产出新版 SceneDraft
（draftVersion += 1，previousVersionId 指回旧版）。

粒度（granularity）控制 prompt 风格：
- minor_fix：保留 80%+ 原文，只针对 brief.items 做局部调整
- scene_rewrite：保留 POV / 主要情节 / 字数预期，按 brief 重新组织叙述

调用方（revision stage）根据 (brief.overallIntent, item_count) 决定粒度，
ReviserAgent 自身不做粒度判定。

**字数控制双层防线**：
1. prompt 端写明字数硬上限（minor_fix ±25%，scene_rewrite 贴 beat.expectedWords ±30%）
2. runtime 端 validate_payload 检查 wordCount，超阈值抛 LLMSchemaError 触发 BaseAgent
   自我修复一次。一次修不好就让 stage 落盘但留 length-check 给下次 validate-chapter 处理。
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from ..errors import LLMSchemaError
from ._base import BaseAgent

# 字数控制阈值
MINOR_FIX_TOLERANCE = 0.25       # minor_fix 粒度下，新版字数偏离旧版超过此比例 → 重写
SCENE_REWRITE_TOLERANCE = 0.30   # scene_rewrite 粒度下，新版字数偏离 beat.expectedWords 超过此比例 → 重写


GRANULARITY_VALUES = ("minor_fix", "scene_rewrite")


class ReviserAgent(BaseAgent):
    agent_id = "reviser"
    stage_id = "revision"
    tier = "medium"
    purpose = "reviser"
    schema_name = "SceneDraft"
    prompt_template_path = "prompts/reviser.system.md"
    response_kind = "json_object"
    max_output_tokens = 8192

    def template_vars(self) -> dict[str, Any]:
        base = super().template_vars()
        ex = self.ctx.extra
        # 与 spec/prompts/reviser.system.md 的占位符对齐
        prev = ex.get("previousDraft", {})
        base["currentDrafts"] = json.dumps([prev], ensure_ascii=False, indent=2)
        base["revisionBriefs"] = json.dumps(ex.get("revisionBriefs", []), ensure_ascii=False, indent=2)
        base["worldSnapshot"] = json.dumps(ex.get("worldSnapshot", {}), ensure_ascii=False, indent=2)
        base["styleProfile"] = json.dumps(ex.get("styleProfile", {}), ensure_ascii=False, indent=2)
        base["characters"] = json.dumps(ex.get("relevantCharacters", []), ensure_ascii=False, indent=2)
        return base

    def build_system_message(self) -> str:
        # 先让 BaseAgent 附 SceneDraft schema 全文
        text = super().build_system_message()
        text = (text + "\n\n" + self._granularity_directive()).strip()
        return text

    def _granularity_directive(self) -> str:
        ex = self.ctx.extra
        prev = ex.get("previousDraft", {})
        items = ex.get("relevantItems", [])
        granularity = ex.get("granularity", "minor_fix")
        beat = ex.get("beat", {})
        expected_words = int(beat.get("expectedWords") or prev.get("wordCount") or 600)

        items_summary_lines = []
        for it in items:
            t = (it.get("target") or {}).get("ref", "?")
            sev = it.get("severity", "?")
            problem = (it.get("issue") or "").strip().replace("\n", " ")[:200]
            sugg = (it.get("suggestion") or "").strip().replace("\n", " ")[:200]
            items_summary_lines.append(f"  - [{sev}] @ `{t}` — {problem}" + (f"（建议：{sugg}）" if sugg else ""))
        items_summary = "\n".join(items_summary_lines) if items_summary_lines else "  - （本场景在 brief 中未列出具体 items，请仅修复直接违规之处。）"

        global_note = (ex.get("globalNote") or "").strip()
        note_block = (
            f"\n\n## 全章备注（来自人类作家）\n\n{global_note}\n"
            if global_note else ""
        )

        prev_wc = int(prev.get("wordCount") or expected_words)
        if granularity == "scene_rewrite":
            low = int(expected_words * (1 - SCENE_REWRITE_TOLERANCE))
            high = int(expected_words * (1 + SCENE_REWRITE_TOLERANCE))
            mode_directive = (
                "## 修订粒度：scene_rewrite（场景重写）\n\n"
                "- 允许重新组织叙述顺序、节奏、修辞，但**必须保留**：POV 角色、视角、主要情节走向、关键道具 / 伏笔；\n"
                "- 修订后所有 must 条目必须被解决；should 尽量；nice 视情况；\n"
                "- 不引入新角色 / 新地点 / 新事件（除非 brief 明确要求）。\n\n"
                f"### ⛔️ 字数硬约束（**输出会被运行时校验，违反则被拒收**）\n\n"
                f"- 目标字数：约 **{expected_words} 字**（Beat.expectedWords）；\n"
                f"- 允许区间：**{low}–{high} 字**（±{int(SCENE_REWRITE_TOLERANCE*100)}%）；\n"
                f"- 超过 {high} 字会被校验直接拒绝，强制重写。"
            )
        else:
            low = int(prev_wc * (1 - MINOR_FIX_TOLERANCE))
            high = int(prev_wc * (1 + MINOR_FIX_TOLERANCE))
            mode_directive = (
                "## 修订粒度：minor_fix（局部修订）\n\n"
                f"- **保留旧版正文 80% 以上**，仅针对下面列出的 items 做局部修改；\n"
                "- 不重写未被指出的段落、不改动结构 / 节奏 / 措辞风格；\n"
                "- 所有 must 条目必须解决，should 尽量解决，nice 视情况。\n\n"
                f"### ⛔️ 字数硬约束（**输出会被运行时校验，违反则被拒收**）\n\n"
                f"- 旧版字数：{prev_wc} 字；\n"
                f"- 允许区间：**{low}–{high} 字**（±{int(MINOR_FIX_TOLERANCE*100)}%）；\n"
                f"- 超过 {high} 字会被校验直接拒绝，强制重写。\n\n"
                "**注意**：本粒度下，brief.items 即使要求「补对白」「加修辞」「放慢节奏」，"
                "也必须**通过等量替换 / 紧凑改写**实现，绝不允许整段堆字。如果实在没空间，"
                "在 notes 中说明「未充分采纳 should 条目，因受字数硬约束」即可。"
            )

        # 修订记账：spec 要求在 notes 中写"本次修订处理了 X / Y 条 brief 条目"
        must_n = sum(1 for it in items if it.get("severity") == "must")
        total_n = len(items)
        rec_directive = (
            "## 修订记账（必须遵守）\n\n"
            f"- 本场景需处理的 brief items 共 {total_n} 条（其中 must {must_n} 条）；\n"
            "- 在 SceneDraft.notes 中以中文写一句话："
            f"\"本次修订处理了 N/{total_n} 条 brief 条目（must {must_n} 必须全部解决）。"
            "未解决的请按 ⟨severity⟩ × ⟨item ref⟩ 列出原因。\"\n"
            "- 在 SceneDraft.revisionBriefIds 中至少写入一个 RevisionBrief id（输入提供）。"
        )

        constraints = (
            "## 输出硬约束（在 SceneDraft schema 之外的额外要求）\n\n"
            f"- `id` 保持与旧版完全相同：`{prev.get('id', '?')}`；\n"
            f"- `chapterId` 必须等于：`{prev.get('chapterId', '?')}`；\n"
            f"- `beatId` 必须等于：`{prev.get('beatId', '?')}`；\n"
            f"- `participants`、`pov`、`location` 保持与旧版一致（除非 brief 要求变更）；\n"
            f"- `status` 输出为 `\"DRAFT\"`（修订完成后回到草稿态，等待重新过 AI 自检）；\n"
            f"- `draftVersion` 由 runtime 在 post_process 中覆盖，可写 1，最终值不重要；\n"
            f"- `body` 必须给出完整新版正文（不是 diff）；\n"
            f"- `wordCount` 不必填，runtime 会按字数重算。"
        )

        items_block = (
            "## 本场景需要处理的 RevisionBriefItem 列表\n\n"
            f"{items_summary}"
        )

        return (
            "\n\n"
            + mode_directive
            + "\n\n"
            + items_block
            + note_block
            + "\n\n"
            + rec_directive
            + "\n\n"
            + constraints
        )

    def build_user_message(self) -> str:
        prev = self.ctx.extra.get("previousDraft", {})
        sid = prev.get("id", "?")
        return (
            f"请基于上面的旧版 SceneDraft（{sid}）+ brief items 输出"
            f" **新版** SceneDraft JSON 对象（含 body 正文 + intents 数组）。\n\n"
            "记得：id / chapterId / beatId 必须保持不变；body 是完整新版正文（不是 diff）；"
            "在 notes 中按记账格式写一句话；revisionBriefIds 写上传入的 brief id。"
        )

    def post_process(self, payload: dict[str, Any]) -> dict[str, Any]:
        payload = super().post_process(payload)
        ex = self.ctx.extra
        prev = ex.get("previousDraft", {})

        # 修订后版本号
        new_version = int(prev.get("draftVersion") or 1) + 1
        payload["draftVersion"] = new_version
        # status 强制 DRAFT，等下一轮 AI 自检
        payload["status"] = "DRAFT"
        # previousVersionId：spec 约定 maxLength:128，写 "<sceneId>:v<N-1>" 形式便于回溯
        if prev.get("id"):
            payload["previousVersionId"] = f"{prev['id']}:v{int(prev.get('draftVersion') or 1)}"
        # revisionBriefIds 兜底
        rb_ids = ex.get("revisionBriefIds") or []
        if rb_ids:
            current = payload.get("revisionBriefIds") or []
            # 合并去重，保持顺序
            merged: list[str] = []
            for rid in list(current) + list(rb_ids):
                if rid and rid not in merged:
                    merged.append(rid)
            payload["revisionBriefIds"] = merged

        # generatedAt 用本次修订时间
        payload["generatedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        # wordCount 重新计算（按字符数，中文）
        body = payload.get("body", "") or ""
        payload["wordCount"] = sum(1 for c in body if not c.isspace())

        # generatedBy：标注是 reviser，不让 LLM 自填 model 字段
        gb = payload.get("generatedBy") or {}
        gb["agentId"] = self.agent_id
        gb["tier"] = self.tier
        gb.pop("model", None)
        payload["generatedBy"] = gb

        # id / chapterId / beatId 不能被 LLM 改：以旧版为准
        for k in ("id", "chapterId", "beatId"):
            if prev.get(k):
                payload[k] = prev[k]

        return payload

    def validate_payload(self, payload: dict[str, Any]) -> None:
        # 先跑 schema 校验
        super().validate_payload(payload)

        # 再做字数偏差校验（Bug 1 修复点）：
        # LLM 在 minor_fix / scene_rewrite 粒度下都可能把字数堆飞。
        # 抛 LLMSchemaError 让 BaseAgent.run 走一次自我修复（prompt 里附问题描述）。
        ex = self.ctx.extra
        granularity = ex.get("granularity", "minor_fix")
        prev = ex.get("previousDraft", {})
        beat = ex.get("beat") or {}
        new_wc = int(payload.get("wordCount") or 0)

        if granularity == "minor_fix":
            prev_wc = int(prev.get("wordCount") or 0)
            if prev_wc <= 0 or new_wc <= 0:
                return
            ratio = abs(new_wc - prev_wc) / prev_wc
            if ratio > MINOR_FIX_TOLERANCE:
                low = int(prev_wc * (1 - MINOR_FIX_TOLERANCE))
                high = int(prev_wc * (1 + MINOR_FIX_TOLERANCE))
                raise LLMSchemaError(
                    f"minor_fix 字数偏离过大：旧版 {prev_wc} 字，新版 {new_wc} 字，"
                    f"偏差 {ratio*100:.1f}%（上限 {MINOR_FIX_TOLERANCE*100:.0f}%）。",
                    validation_errors=[
                        f"wordCount: 新版 {new_wc} 不在允许区间 [{low}, {high}]；"
                        "请仅通过等量替换 / 紧凑改写来落实 brief items，禁止整段加字。"
                    ],
                )
        elif granularity == "scene_rewrite":
            expected = int(beat.get("expectedWords") or prev.get("wordCount") or 600)
            if expected <= 0 or new_wc <= 0:
                return
            ratio = abs(new_wc - expected) / expected
            if ratio > SCENE_REWRITE_TOLERANCE:
                low = int(expected * (1 - SCENE_REWRITE_TOLERANCE))
                high = int(expected * (1 + SCENE_REWRITE_TOLERANCE))
                raise LLMSchemaError(
                    f"scene_rewrite 字数偏离 Beat.expectedWords 过大：预期 {expected} 字，"
                    f"新版 {new_wc} 字，偏差 {ratio*100:.1f}%（上限 {SCENE_REWRITE_TOLERANCE*100:.0f}%）。",
                    validation_errors=[
                        f"wordCount: 新版 {new_wc} 不在允许区间 [{low}, {high}]；"
                        "请精简（合并描写 / 删减冗余）使其落入区间。"
                    ],
                )
