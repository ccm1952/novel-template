# 该文件由 Cursor 自动生成
"""ChapterSplitterAgent。

把 StoryOutline 拆成 Chapter[]。

特殊点：
- 产物是数组（example 里 chapters/chapters.json 是裸数组），但 BaseAgent
  默认 JSON parser 只识别 dict 顶层。所以让 LLM 输出 {chapters: Chapter[]}
  对象，Stage 层落盘时取出 chapters 数组写成裸 array；
- 与 CharacterDesigner 一样走 override 的 validate_payload 做逐项校验。
"""
from __future__ import annotations

import json
from typing import Any

from ..errors import LLMSchemaError
from ..validators import validate_against
from ._base import BaseAgent


class ChapterSplitterAgent(BaseAgent):
    agent_id = "chapter-splitter"
    stage_id = "chapter-split"
    tier = "medium"
    purpose = "chapter-splitter"
    schema_name = None  # 复合产物 {chapters: [...]}
    prompt_template_path = "prompts/chapter-splitter.system.md"
    response_kind = "json_object"
    max_output_tokens = 8192

    # ─── prompt 拼装 ──────────────────────────────────────

    def template_vars(self) -> dict[str, Any]:
        base = super().template_vars()
        ex = self.ctx.extra
        base["storyOutline"] = json.dumps(ex.get("storyOutline", {}), ensure_ascii=False, indent=2)
        base["characters"] = json.dumps(ex.get("characters", []), ensure_ascii=False, indent=2)
        base["relationships"] = json.dumps(ex.get("relationships", []), ensure_ascii=False, indent=2)
        base["worldSetting"] = json.dumps(ex.get("worldSetting", {}), ensure_ascii=False, indent=2)
        base["targetWords"] = ex.get("targetWords", 7000)
        base["minChapters"] = ex.get("minChapters", 3)
        base["maxChapters"] = ex.get("maxChapters", 6)
        return base

    def build_system_message(self) -> str:
        text = ""
        if self.prompt_template_path:
            path = self.ctx.global_config.spec_dir / self.prompt_template_path
            text = self.render_template(path.read_text(encoding="utf-8"))

        chapter_schema = self._read_schema("Chapter")
        chapter_required = chapter_schema.get("required", [])
        characters = self.ctx.extra.get("characters", [])
        outline = self.ctx.extra.get("storyOutline", {})
        valid_char_ids = [c.get("id") for c in characters if c.get("id")]
        valid_node_ids = [n.get("id") for n in outline.get("nodes", []) if n.get("id")]
        valid_act_ids = [a.get("id") for a in outline.get("acts", []) if a.get("id")]

        directive = (
            "# 严格 JSON 输出契约\n\n"
            "原 prompt 模板说「输出 Chapter[]」。本 runtime 实际要求你输出对象包装：\n"
            "```json\n"
            "{ \"chapters\": [ /* Chapter 对象数组 */ ] }\n"
            "```\n"
            "顶层**仅**两个字段不可：只有 `chapters`。其中每一项严格符合 Chapter.schema.json：\n\n"
            "- 必填顶层字段：" + ", ".join(f"`{x}`" for x in chapter_required) + "；\n"
            "- 仅使用 schema 中声明的字段名（`additionalProperties: false` 是硬约束）；\n"
            "- `status` 必须为 `\"PLANNED\"`（其余 enum 值在创作完成后由系统流转，不要预设）；\n"
            "- `index` 从 1 开始递增连续；\n"
            "- `participantIds` 每项必须取自现有角色 ID 列表：" + str(valid_char_ids) + "；\n"
            "- `outlineNodeIds` 每项必须取自 outline.nodes 的 id 列表：" + str(valid_node_ids[:20]) + ("（…）" if len(valid_node_ids) > 20 else "") + "；\n"
            "- `actId` 必须是 outline.acts[*].id 之一：" + str(valid_act_ids) + "；\n"
            "- `actPosition` 取值：`opening` / `rising` / `midpoint` / `climax` / `resolution`；\n"
            "- 章节按 `storyTimeStart` 升序、区间不重叠；\n"
            "- 短篇章节数取 [minChapters, maxChapters] 范围内的小值（默认 3-4 章）。\n\n"
            "## Chapter.schema.json\n\n"
            "```json\n" + json.dumps(chapter_schema, ensure_ascii=False, indent=2) + "\n```\n\n"
            "# 输出方式\n\n"
            "**只输出一个 JSON 对象** `{\"chapters\": [...]}`。不要任何前后文字 / 注释 / 围栏。"
        )
        return (text + "\n\n" + directive).strip()

    def _read_schema(self, name: str) -> dict[str, Any]:
        p = self.ctx.global_config.schemas_dir / f"{name}.schema.json"
        return json.loads(p.read_text(encoding="utf-8"))

    def build_user_message(self) -> str:
        return "请按上述契约输出 { chapters: Chapter[] }。"

    # ─── 后处理 + 校验 ────────────────────────────────────

    def post_process(self, payload: dict[str, Any]) -> dict[str, Any]:
        chapters = payload.get("chapters") or []
        for i, c in enumerate(chapters, start=1):
            self.apply_envelope(c, "Chapter")
            c.setdefault("status", "PLANNED")
            c.setdefault("index", i)
            if "id" not in c or not c["id"]:
                c["id"] = f"ch-ep{i:02d}"
        return {"chapters": chapters}

    def validate_payload(self, payload: dict[str, Any]) -> None:
        sd = self.ctx.global_config.schemas_dir
        chapters = payload.get("chapters") or []
        if not isinstance(chapters, list):
            raise LLMSchemaError(
                "chapters 必须是数组。",
                validation_errors=["chapters: must be an array"],
            )
        all_errors: list[str] = []
        for i, c in enumerate(chapters):
            errs = validate_against(c, "Chapter", sd)
            for e in errs:
                all_errors.append(f"chapters[{i}]({c.get('id','?')}).{e}")
        # 跨章一致性的最基础检查
        starts = [c.get("storyTimeStart") for c in chapters]
        if any(s is None for s in starts):
            all_errors.append("某章缺 storyTimeStart")
        if all_errors:
            raise LLMSchemaError(
                f"chapters 不符合 schema：{len(all_errors)} 处问题。",
                validation_errors=all_errors,
            )
