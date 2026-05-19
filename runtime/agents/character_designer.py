# 该文件由 Cursor 自动生成
"""CharacterDesignerAgent。

完整版应按 spec/agents/character-designer.md 的 hook 序列依次调用每个扩展模块；
MVP 简化为单次大调用，让 LLM 直接产出 characters[] + relationships[]，由
Agent 自己逐项 schema 校验。

特殊点：
- 产物是 {characters, relationships} 复合对象，单 schema_name 表达不了，所以
  schema_name 设为 None，改 override `build_system_message` 把 Character 和
  Relationship 两个 schema 全文都附到 prompt 里；
- override `validate_payload` 做逐项校验，错误聚合后抛 LLMSchemaError，让
  BaseAgent 触发 LLM 自我修复。
"""
from __future__ import annotations

import json
import uuid
from typing import Any

from ..errors import LLMSchemaError
from ..validators import validate_against
from ._base import BaseAgent


class CharacterDesignerAgent(BaseAgent):
    agent_id = "character-designer"
    stage_id = "preparation"
    tier = "medium"
    purpose = "character-designer"
    schema_name = None  # 走自定义校验
    prompt_template_path = "prompts/character-designer.system.md"
    response_kind = "json_object"

    # ─── prompt 拼装 ──────────────────────────────────────

    def template_vars(self) -> dict[str, Any]:
        base = super().template_vars()
        base["storyBrief"] = json.dumps(self.ctx.extra.get("storyBrief", {}), ensure_ascii=False, indent=2)
        base["worldSetting"] = json.dumps(self.ctx.extra.get("worldSetting", {}), ensure_ascii=False, indent=2)
        ext_list = self.ctx.project.enabled_extensions
        char_exts = [e for e in ext_list if e.startswith("ext.character.")]
        base["enabledExtensionsForCharacter"] = ", ".join(char_exts) or "（无）"
        return base

    def build_system_message(self) -> str:
        """BaseAgent 因为 schema_name=None 不会自动附 schema；这里手动附两份。"""
        text = ""
        if self.prompt_template_path:
            path = self.ctx.global_config.spec_dir / self.prompt_template_path
            text = self.render_template(path.read_text(encoding="utf-8"))

        char_schema = self._read_schema("Character")
        rel_schema = self._read_schema("Relationship")
        goal_schema = self._read_schema("Goal")  # Character.goals[] 通过 $ref 引这个
        char_required = char_schema.get("required", [])
        rel_required = rel_schema.get("required", [])

        ext_list = self.ctx.project.enabled_extensions
        char_exts_short = [e.split("@")[0] for e in ext_list if e.startswith("ext.character.")]
        only_base = char_exts_short == ["ext.character.base"]

        directive = (
            "# 严格 JSON 输出契约\n\n"
            "你的输出必须严格符合下面给出的两份 JSON Schema。违反任何一条都会被校验拒收：\n\n"
            "- 输出顶层是一个对象，且**仅**包含两个字段：`characters`（数组）、`relationships`（数组）；\n"
            "- `characters[*]` 的每一项严格符合 Character.schema.json；\n"
            "- `relationships[*]` 的每一项严格符合 Relationship.schema.json；\n"
            "- 仅使用 schema 中**声明的字段名**（顶层与各对象的 `additionalProperties: false` 是硬约束）；\n"
            "- 严格遵守每个字段的**类型** / `enum` / `minLength` / `minItems` 等约束；\n"
            "- Character 必填顶层字段：" + ", ".join(f"`{x}`" for x in char_required) + "；\n"
            "- Character.core 必填子字段：" + ", ".join(f"`{x}`" for x in char_schema.get("properties", {}).get("core", {}).get("required", [])) + "；\n"
            "- Relationship 必填字段：" + ", ".join(f"`{x}`" for x in rel_required) + "；\n"
            "- 严禁把 `name` / `id` / `summary` 这类顶层字段塞到 `core` 里；注意 schema 里它们的层级；\n"
            "- 不要臆造 schema 未声明的字段；表达 schema 没覆盖的细节就写到 `notes`（若 schema 有）；\n"
            "- 注意 **Relationship 顶层没有 `projectId` 字段**（与 Character 不同），不要补 projectId。\n\n"
            "# 输出体积控制（重要）\n\n"
            "为了不超出输出 token 限额，请遵守：\n"
            f"- 角色数量取 `brief.constraints` 范围的**下限**（无范围则 3 个），当前启用的角色扩展：{', '.join(char_exts_short) or '（无）'}；\n"
            + ("- **`modules` 字段输出空对象 `{}`** —— 当前项目只启用了 `ext.character.base`，未启用 background / personality / appearance / speech / arc 等扩展，不要去填这些模块；\n"
               if only_base else
               "- `modules` 只填**当前已启用**扩展对应的子节点（参见上面的扩展列表），未启用的模块**留空**；\n")
            + "- 每个 character 的描述性字段（`oneLiner` / `summary` / `notes` 等）控制在 1-2 句话，不要长段；\n"
            "- relationships 是 N×(N-1) 项有向关系（N 是角色数）：3 角色 = 6 条，4 角色 = 12 条；先生成主角与其他角色的关系，再补其他角色之间的；\n"
            "- 每个 relationship 的 `notes` / `history` 等可选字段尽量留空或一句话。\n\n"
            "## Character.schema.json\n\n"
            "```json\n" + json.dumps(char_schema, ensure_ascii=False, indent=2) + "\n```\n\n"
            "## Relationship.schema.json\n\n"
            "```json\n" + json.dumps(rel_schema, ensure_ascii=False, indent=2) + "\n```\n\n"
            "## Goal.schema.json（Character.core.goals[] 通过 $ref 引用此 schema）\n\n"
            "**重要**：每个 goal 的 `id` 必须以 `goal-` 前缀开头（如 `goal-belong`、`goal-academic-rank`），"
            "不能写成 `g1` / `g2` 之类。`upstreamGoalId` 同理。\n\n"
            "```json\n" + json.dumps(goal_schema, ensure_ascii=False, indent=2) + "\n```\n\n"
            "# 输出方式\n\n"
            "**只输出一个 JSON 对象**，形如：\n"
            "```json\n"
            "{ \"characters\": [ /* Character[] */ ], \"relationships\": [ /* Relationship[] */ ] }\n"
            "```\n"
            "不要任何前后文字、不要任何注释、不要 Markdown 围栏。"
        )
        return (text + "\n\n" + directive).strip()

    def _read_schema(self, name: str) -> dict[str, Any]:
        p = self.ctx.global_config.schemas_dir / f"{name}.schema.json"
        return json.loads(p.read_text(encoding="utf-8"))

    def build_user_message(self) -> str:
        return "请按上述契约输出 characters[] 与 relationships[]。"

    # ─── 后处理 + 校验 ────────────────────────────────────

    def post_process(self, payload: dict[str, Any]) -> dict[str, Any]:
        chars = payload.get("characters") or []
        rels = payload.get("relationships") or []
        for c in chars:
            self.apply_envelope(c, "Character")
            if "id" not in c or not c["id"]:
                c["id"] = f"ch-{uuid.uuid4().hex[:12]}"
        for r in rels:
            # Relationship 顶层无 projectId；先清掉 LLM 误加的，再用 envelope 补允许的字段
            r.pop("projectId", None)
            self.apply_envelope(r, "Relationship")
            if "id" not in r or not r["id"]:
                r["id"] = f"rel-{uuid.uuid4().hex[:12]}"
        return {"characters": chars, "relationships": rels}

    def validate_payload(self, payload: dict[str, Any]) -> None:
        sd = self.ctx.global_config.schemas_dir
        all_errors: list[str] = []
        chars = payload.get("characters") or []
        rels = payload.get("relationships") or []
        if not isinstance(chars, list):
            all_errors.append("characters: must be an array")
        if not isinstance(rels, list):
            all_errors.append("relationships: must be an array")
        for i, c in enumerate(chars if isinstance(chars, list) else []):
            errs = validate_against(c, "Character", sd)
            for e in errs:
                all_errors.append(f"characters[{i}]({c.get('id','?')}).{e}")
        for i, r in enumerate(rels if isinstance(rels, list) else []):
            errs = validate_against(r, "Relationship", sd)
            for e in errs:
                all_errors.append(f"relationships[{i}]({r.get('id','?')}).{e}")
        if all_errors:
            raise LLMSchemaError(
                f"characters+relationships 不符合 schema：{len(all_errors)} 处问题。",
                validation_errors=all_errors,
            )

