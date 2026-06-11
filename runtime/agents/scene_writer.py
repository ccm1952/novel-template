# 该文件由 Cursor 自动生成
"""SceneWriterAgent。

把一个 Beat 写成一个 SceneDraft（含 body 正文 + intents 数组）。

MVP 简化：CharacterVoicer 不单独调用，而是让 SceneWriter 在同一次 LLM 调用里
先内部构思每位在场角色的 intent，再渲染正文，最后把 intents 也作为输出字段。
这样 1 个 beat = 1 次 LLM 调用，省 token 又省时间。后续若要拆开做差异化训练，
再独立实现 CharacterVoicer。
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from ._base import BaseAgent


class SceneWriterAgent(BaseAgent):
    agent_id = "scene-writer"
    stage_id = "drafting"
    tier = "medium"
    purpose = "scene-writer"
    schema_name = "SceneDraft"
    prompt_template_path = "prompts/scene-writer.system.md"
    response_kind = "json_object"
    # 一个场景 600-1500 字中文 ≈ 2-5k tokens + intents + metadata，留余量
    max_output_tokens = 8192

    def template_vars(self) -> dict[str, Any]:
        base = super().template_vars()
        ex = self.ctx.extra
        base["beat"] = json.dumps(ex.get("beat", {}), ensure_ascii=False, indent=2)
        base["worldSnapshot"] = json.dumps(ex.get("worldSnapshot", {}), ensure_ascii=False, indent=2)
        base["styleProfile"] = json.dumps(ex.get("styleProfile", {}), ensure_ascii=False, indent=2)
        base["relevantCharacters"] = json.dumps(ex.get("relevantCharacters", []), ensure_ascii=False, indent=2)
        # 注入与 beat 在场角色相关的 Relationship 列表（drafting 已按 beat.participantIds 过滤）。
        # LLM 输出 exitState.relationshipDeltas[].relationshipId 时必须从这里选。
        base["relevantRelationships"] = json.dumps(ex.get("relevantRelationships", []), ensure_ascii=False, indent=2)
        chapter = ex.get("chapter") or {}
        base["chapterSummary"] = chapter.get("summary") or chapter.get("title") or ""
        base["chapterPurpose"] = chapter.get("purpose") or ""
        base["writingDirectivesText"] = ex.get("writingDirectivesText", "（无额外写作指令）")
        base["intents"] = (
            "请在 SceneDraft.intents 中为每位 beat 在场角色输出一项 Intent"
            "（characterId、actionSummary 必填；drivenByGoalId、dialogueGist、emotion 建议填写）。"
            "正文 body 须与 intents 对齐。"
        )
        base["styleExamples"] = json.dumps(ex.get("styleExamples", []), ensure_ascii=False, indent=2)
        return base

    def build_system_message(self) -> str:
        # 让 BaseAgent 默认逻辑附 SceneDraft schema 全文
        text = super().build_system_message()

        # 额外约束：location 必须从 worldSetting.places[].id 中选；participants 严格取自 beat.participantIds。
        # WorldSnapshot 里目前不冗余 places，所以走 worldSetting 这边拿。
        world_setting = self.ctx.extra.get("worldSetting", {})
        place_ids = [p.get("id") for p in world_setting.get("places", []) if p.get("id")]
        beat = self.ctx.extra.get("beat", {})
        beat_pids = beat.get("participantIds", [])
        beat_loc = beat.get("location", "")

        # 把可用的 relationship id 罗列出来，避免 LLM 在 exitState.relationshipDeltas 里臆造。
        relevant_rels = self.ctx.extra.get("relevantRelationships", []) or []
        rel_ids = [r.get("id") for r in relevant_rels if r.get("id")]

        extra_directive = (
            "\n\n# 本场景的硬约束（在 schema 之外的额外要求）\n\n"
            f"- `chapterId` 必须等于 `{beat.get('chapterId','')}`；\n"
            f"- `beatId` 必须等于 `{beat.get('id','')}`；\n"
            f"- `participants` 严格取自 beat.participantIds：`{beat_pids}`；\n"
            f"- `location` 必须从 worldSetting.places[].id 中选；可选列表：`{place_ids}`；"
            f"若 beat.location 是描述性文字（如「教室」），请把它映射到最合适的 place id；\n"
            f"  beat 原始 location 字段是：`{beat_loc}`；\n"
            "- `status` 必须为 `\"DRAFT\"`（这是首发草稿，后续 AI 自检和 HITL 自然推动状态）；\n"
            "- `draftVersion` 必须为 `1`；\n"
            "- `body` 是完整中文正文，约 beat.expectedWords ±30%；\n"
            "- 必须包含 `intents` 数组：每位 beat 在场角色一项，含 `characterId`、`actionSummary` 必填；\n"
            "- `id` 命名约定：`scene-<chapterId 后半段>-<beat.index 两位数字>`，例如 beat-ch-ep01-01 → `scene-ep01-01`；\n"
            f"- `exitState.characterEmotions[].characterId` 必须从 beat.participantIds 中选：`{beat_pids}`；\n"
            f"- `exitState.relationshipDeltas[].relationshipId` 必须从下面列表中选（无可选时该数组留空）：`{rel_ids}`；\n"
            "- `exitState` 字段表达本场景结束后角色情绪与关系的变化，是 drafting stage 写 scene_confirmed.consequences 的依据。"
            "数值过大会被 schema 拒绝（情绪 stress/energy ∈ [0,1]，关系 delta ∈ [-0.5,0.5]）；无变化时整段省略或留空数组皆可。\n"
            f"- 本章背景梗概（**仅供理解，禁止在本场景写完**）："
            f"{self.ctx.extra.get('chapter', {}).get('summary', '（无）')}；\n"
            f"- 本章叙事目的：{self.ctx.extra.get('chapter', {}).get('purpose', '（无）')}；\n"
            f"- 本章写作指令：\n{self.ctx.extra.get('writingDirectivesText', '（无）')}\n"
            f"- 须遵守的规则与禁忌：\n{self.ctx.extra.get('rulesPromptText', '（无）')}\n\n"
            "## 章内场景链（必须遵守）\n\n"
            f"### 本章已写场景（禁止重复其中主事件）\n"
            f"{self.ctx.extra.get('priorScenesInChapter', '（无）')}\n\n"
            f"### 上一场景正文末尾（下一场景须紧接此处继续）\n"
            f"{self.ctx.extra.get('previousSceneTail', '（无）')}\n\n"
            f"### 上一 Beat 收尾锚点\n"
            f"{self.ctx.extra.get('previousBeatClosingHook', '（无）')}\n\n"
            f"### 本 Beat 边界\n"
            f"{self.ctx.extra.get('beatBoundaryBlock', '')}\n\n"
            f"### 前序已完成主事件（严禁重复）\n"
            f"{self.ctx.extra.get('completedEventsBlock', '（无）')}\n\n"
            "**硬规则**：\n"
            "- 只写当前 Beat 的时间片；不得把后续 Beat 的情节提前写完；\n"
            "- 若上一场景已完成某事件（如测验出结果、已离场），本场景不得从头再演一遍；\n"
            "- 正文开头须自然承接「上一场景末尾」或本 Beat openingHook；\n"
            "- 正文结尾须落在本 Beat closingHook 所描述的状态。"
        )
        return (text + extra_directive).strip()

    def build_user_message(self) -> str:
        return (
            "请基于上面的 Beat / WorldSnapshot / StyleProfile / 在场角色档案，输出一份"
            " SceneDraft JSON 对象（含 body 正文 + intents 数组）。"
        )

    def post_process(self, payload: dict[str, Any]) -> dict[str, Any]:
        # SceneDraft 顶层 required: ['id','projectId','chapterId','beatId','draftVersion','status','body','generatedAt']
        # 顶层无 createdAt（用 generatedAt）。BaseAgent.apply_envelope 会处理 projectId；createdAt 不补。
        payload = super().post_process(payload)
        # generatedAt 必填，由 runtime 补，避免 LLM 时区写错
        payload["generatedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        payload.setdefault("draftVersion", 1)
        payload.setdefault("status", "DRAFT")

        # 计算 wordCount（中文按字符数）
        body = payload.get("body", "") or ""
        if body and "wordCount" not in payload:
            payload["wordCount"] = len(body)

        # 若 LLM 没给 id 或 id 不符合规则，按 beat 推一个
        beat = self.ctx.extra.get("beat", {})
        if "id" not in payload or not payload.get("id"):
            chapter_id = beat.get("chapterId", "")
            short = chapter_id[3:] if chapter_id.startswith("ch-") else chapter_id
            payload["id"] = f"scene-{short}-{beat.get('index', 1):02d}"

        # generatedBy 由 runtime 覆写：LLM 自己填 model 容易瞎填（曾经出现 model=gpt-4 但实际是 DeepSeek 调的）。
        # 这里强制用真实 agent_id / tier，model 字段由 LLMClient 在 trace 时已经记过，
        # SceneDraft 这里先不强写 model（避免猜错）；后续可由 stage 注入。
        gb = payload.get("generatedBy") or {}
        gb["agentId"] = self.agent_id
        gb["tier"] = self.tier
        gb.pop("model", None)  # 让真实 model 由 trace 文件留底，避免误导审计
        payload["generatedBy"] = gb
        return payload
