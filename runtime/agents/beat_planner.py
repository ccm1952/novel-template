# 该文件由 Cursor 自动生成
"""BeatPlannerAgent。

把单个 Chapter 拆为 Beat[]，每个 Beat 对应一个具体场景。

与 ChapterSplitter 同模式：LLM 输出 {beats: Beat[]}，Stage 层取出数组落盘。
"""
from __future__ import annotations

import json
from typing import Any

from ..errors import LLMSchemaError
from ..validators import validate_against
from ._base import BaseAgent


class BeatPlannerAgent(BaseAgent):
    agent_id = "beat-planner"
    stage_id = "beat-planning"
    tier = "medium"
    purpose = "beat-planner"
    schema_name = None
    prompt_template_path = "prompts/beat-planner.system.md"
    response_kind = "json_object"
    max_output_tokens = 8192

    def template_vars(self) -> dict[str, Any]:
        base = super().template_vars()
        ex = self.ctx.extra
        base["chapter"] = json.dumps(ex.get("chapter", {}), ensure_ascii=False, indent=2)
        base["outlineSummary"] = json.dumps(ex.get("outlineSummary", {}), ensure_ascii=False, indent=2)
        base["worldSnapshot"] = json.dumps(ex.get("worldSnapshot", {}), ensure_ascii=False, indent=2)
        base["relevantCharacters"] = json.dumps(ex.get("relevantCharacters", []), ensure_ascii=False, indent=2)
        base["relevantRelationships"] = json.dumps(ex.get("relevantRelationships", []), ensure_ascii=False, indent=2)
        base["writingDirectivesText"] = ex.get("writingDirectivesText", "（无额外写作指令）")
        base["rulesPromptText"] = ex.get("rulesPromptText", "（无）")
        return base

    def build_system_message(self) -> str:
        text = ""
        if self.prompt_template_path:
            path = self.ctx.global_config.spec_dir / self.prompt_template_path
            text = self.render_template(path.read_text(encoding="utf-8"))

        beat_schema = self._read_schema("Beat")
        beat_required = beat_schema.get("required", [])
        chapter = self.ctx.extra.get("chapter", {})
        chars = self.ctx.extra.get("relevantCharacters", [])
        valid_char_ids = [c.get("id") for c in chars if c.get("id")]
        valid_outline_ids = chapter.get("outlineNodeIds", [])

        directive = (
            "# 严格 JSON 输出契约\n\n"
            "原 prompt 模板说「输出 Beat[]」。本 runtime 要求你输出对象包装：\n"
            "```json\n"
            "{ \"beats\": [ /* Beat 对象数组 */ ] }\n"
            "```\n"
            "顶层**只有** `beats` 一个字段。其中每一项严格符合 Beat.schema.json：\n\n"
            "- 必填顶层字段：" + ", ".join(f"`{x}`" for x in beat_required) + "；\n"
            "- `chapterId` 必须等于：`" + chapter.get("id", "") + "`；\n"
            "- `index` 从 1 开始连续；\n"
            "- `participantIds` 仅取自本章 `participantIds` 范围内：" + str(chapter.get("participantIds", [])) + "；\n"
            "- `outlineNodeIds` 仅取自本章 `outlineNodeIds`：" + str(valid_outline_ids) + "；全部 beat 的 outlineNodeIds 并集必须 ⊇ 本章 outlineNodeIds；\n"
            "- 各 beat `storyTime` 单调递增（ISO 8601 字符串）；\n"
            "- 本章按 2-5 个 beat 控制；每个 beat `expectedWords` 之和与 Chapter.estimatedWords 偏差 ≤ 20%；\n"
            f"- 本章梗概 summary：`{chapter.get('summary', '')}`；purpose：`{chapter.get('purpose', '')}`；\n"
            f"- 本章写作指令：\n{self.ctx.extra.get('writingDirectivesText', '（无）')}\n"
            f"- 须遵守的规则：\n{self.ctx.extra.get('rulesPromptText', '（无）')}\n"
            "- 仅使用 schema 中声明的字段名（`additionalProperties: false` 是硬约束）；\n"
            "- 角色 ID 列表（参考）：" + str(valid_char_ids) + "。\n\n"
            "## Beat.schema.json\n\n"
            "```json\n" + json.dumps(beat_schema, ensure_ascii=False, indent=2) + "\n```\n\n"
            "# 输出方式\n\n"
            "**只输出一个 JSON 对象** `{\"beats\": [...]}`。不要任何前后文字 / 注释 / 围栏。"
        )
        return (text + "\n\n" + directive).strip()

    def _read_schema(self, name: str) -> dict[str, Any]:
        p = self.ctx.global_config.schemas_dir / f"{name}.schema.json"
        return json.loads(p.read_text(encoding="utf-8"))

    def build_user_message(self) -> str:
        return "请按上述契约输出 { beats: Beat[] }。"

    def post_process(self, payload: dict[str, Any]) -> dict[str, Any]:
        beats = payload.get("beats") or []
        chapter = self.ctx.extra.get("chapter", {})
        chapter_id = chapter.get("id", "")
        for i, b in enumerate(beats, start=1):
            # Beat 顶层无 createdAt；先清掉 LLM 误加的，再用 envelope 补允许的字段
            b.pop("createdAt", None)
            self.apply_envelope(b, "Beat")
            b.setdefault("chapterId", chapter_id)
            b.setdefault("index", i)
            if "id" not in b or not b["id"]:
                b["id"] = f"beat-{chapter_id[3:] if chapter_id.startswith('ch-') else chapter_id}-{i:02d}"
        return {"beats": beats}

    def validate_payload(self, payload: dict[str, Any]) -> None:
        sd = self.ctx.global_config.schemas_dir
        beats = payload.get("beats") or []
        if not isinstance(beats, list):
            raise LLMSchemaError(
                "beats 必须是数组。",
                validation_errors=["beats: must be an array"],
            )
        if len(beats) < 1:
            raise LLMSchemaError(
                "至少需要 1 个 beat。",
                validation_errors=["beats: must have at least 1 item"],
            )
        all_errors: list[str] = []
        for i, b in enumerate(beats):
            errs = validate_against(b, "Beat", sd)
            for e in errs:
                all_errors.append(f"beats[{i}]({b.get('id','?')}).{e}")
        if all_errors:
            raise LLMSchemaError(
                f"beats 不符合 schema：{len(all_errors)} 处问题。",
                validation_errors=all_errors,
            )
