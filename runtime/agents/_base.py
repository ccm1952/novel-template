# 该文件由 Cursor 自动生成
"""Agent 基类。

每个 Agent 三步：
1. 拼 prompt（读 spec/prompts/<agent>.system.md + 上下文变量替换 + 自动附 schema 全文）
2. 调 LLM
3. 解析输出 + 校验

子类只需 override：
- agent_id / stage_id / tier / purpose / prompt_template_path
- schema_name（产物对应的 spec/schemas/*.schema.json）
- build_user_message(context)
- post_process(payload, context)  # 可选；最后一次清洗

关键设计：
- 若 schema_name 不为空，build_system_message 末尾自动追加完整 schema JSON +
  严格契约说明。这是让 LLM 按字段名 / 类型 / enum 严格输出的最稳办法（OpenAI
  兼容厂商的 strict json_schema 支持参差，prompt 内嵌 schema 是最大公约数）。
"""
from __future__ import annotations

import json
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config import GlobalConfig, ProjectConfig, Tier
from ..errors import LLMSchemaError
from ..llm import ChatMessage, ChatMetadata, LLMClient, ResponseFormat
from ..validators import parse_json_from_llm, validate_or_raise


@dataclass
class AgentContext:
    project: ProjectConfig
    global_config: GlobalConfig
    llm: LLMClient
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentResult:
    payload: dict[str, Any]
    raw_content: str
    model: str
    usage_total_tokens: int


class BaseAgent(ABC):
    agent_id: str
    stage_id: str
    tier: Tier = "medium"
    purpose: str = "generic"
    schema_name: str | None = None  # 不需要 schema 校验时设 None
    prompt_template_path: str = ""  # 相对 spec/ 的路径，如 "prompts/intake.system.md"
    response_kind: str = "json_object"  # json_object / text
    # 默认 max_output_tokens；子类可覆盖。DeepSeek-chat 上限 8192，多数厂商也支持 8192。
    max_output_tokens: int = 8192

    def __init__(self, ctx: AgentContext) -> None:
        self.ctx = ctx

    # ─── 子类实现 ─────────────────────────────────────────

    @abstractmethod
    def build_user_message(self) -> str:
        """根据当前 AgentContext 拼用户输入。"""
        raise NotImplementedError

    def build_system_message(self) -> str:
        """默认从 spec/prompts/<agent>.system.md 读，并做变量替换；
        若声明了 schema_name，则在末尾追加 schema 全文 + 严格契约说明。"""
        text = ""
        if self.prompt_template_path:
            path = self.ctx.global_config.spec_dir / self.prompt_template_path
            text = path.read_text(encoding="utf-8")
            text = self.render_template(text)

        if self.schema_name and self.response_kind == "json_object":
            text = (text + "\n\n" + self.build_schema_directive()).strip()
        return text

    def build_schema_directive(self) -> str:
        """生成「严格按 schema 输出」的指令段（schema 全文 + 常见坑提示）。"""
        schema_path = self.ctx.global_config.schemas_dir / f"{self.schema_name}.schema.json"
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        schema_text = json.dumps(schema, ensure_ascii=False, indent=2)
        required = schema.get("required", [])
        return (
            "# 严格 JSON 输出契约\n\n"
            "你的输出**必须**严格符合下面这份 JSON Schema。违反以下任何一条都会被校验拒收：\n\n"
            "- 仅使用 schema 中**声明的字段名**（schema 顶层与各对象的 `additionalProperties: false` 是硬约束）；\n"
            "- 严格遵守每个字段的**类型**：`type: array` 必须输出 JSON 数组，不可写成逗号分隔字符串；\n"
            "  `type: object` 必须输出 JSON 对象；`enum` 必须从枚举值中**原样**选择；\n"
            "- 字符串长度、数组项数、数值范围等约束（`minLength` / `maxLength` / `minItems` / `minimum` / `maximum`）必须满足；\n"
            "- 必填字段（`required`）一个都不能缺：" + ", ".join(f"`{x}`" for x in required) + "；\n"
            "- 严禁臆造 schema 未声明的字段；如果想表达 schema 没明确支持的细节，写到 `notes` 字段（若 schema 有此字段）。\n\n"
            "## JSON Schema 全文（Draft 2020-12）\n\n"
            "```json\n" + schema_text + "\n```\n\n"
            "# 输出方式\n\n"
            "**只输出一个 JSON 对象**。不要任何前后文字、不要任何注释、不要 Markdown 围栏。"
        )

    def render_template(self, text: str) -> str:
        """{{var}} 占位符替换。默认替换通用上下文，子类可扩展。"""
        vars_map = self.template_vars()
        for k, v in vars_map.items():
            text = text.replace("{{" + k + "}}", str(v))
        return text

    def template_vars(self) -> dict[str, Any]:
        return {
            "projectId": self.ctx.project.id,
            "title": self.ctx.project.title,
            "language": self.ctx.project.language,
            "nowIso": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "preferredLanguage": self.ctx.project.language,
            "lengthCategory": self.ctx.project.length_category,
        }

    def post_process(self, payload: dict[str, Any]) -> dict[str, Any]:
        """落盘前对 LLM 输出做最小清洗。

        默认行为：若声明了 self.schema_name，则按目标 schema 实际声明的顶层字段
        补 envelope（projectId / createdAt）。这避免给某些 schema（如 Beat / SceneDraft）
        误加它们不接受的字段引发 `additionalProperties` 报错。
        """
        if self.schema_name:
            payload = self.apply_envelope(payload, self.schema_name)
        return payload

    def apply_envelope(self, payload: dict[str, Any], schema_name: str) -> dict[str, Any]:
        """按 <schema_name>.schema.json 顶层声明，setdefault 一组公共字段。

        - projectId：仅当 schema 顶层声明了 projectId 时补
        - createdAt：仅当 schema 顶层声明了 createdAt 时补
        其他字段（如 SceneDraft.generatedAt / WorldSnapshot.builtAt）由具体 Agent 自己处理。
        """
        env = self._envelope_for(schema_name)
        for k, v in env.items():
            payload.setdefault(k, v)
        return payload

    def _envelope_for(self, schema_name: str) -> dict[str, Any]:
        schema = self._load_schema_cached(schema_name)
        top_props = schema.get("properties", {})
        out: dict[str, Any] = {}
        if "projectId" in top_props:
            out["projectId"] = self.ctx.project.id
        if "createdAt" in top_props:
            out["createdAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return out

    def _load_schema_cached(self, schema_name: str) -> dict[str, Any]:
        # 简单缓存：BaseAgent 内一次性读到 self.__schemas
        cache = getattr(self, "_schemas_cache", None)
        if cache is None:
            cache = {}
            object.__setattr__(self, "_schemas_cache", cache)
        if schema_name not in cache:
            p = self.ctx.global_config.schemas_dir / f"{schema_name}.schema.json"
            cache[schema_name] = json.loads(p.read_text(encoding="utf-8"))
        return cache[schema_name]

    def validate_payload(self, payload: dict[str, Any]) -> None:
        """子类可 override；默认按 self.schema_name 整体校验。

        校验失败必须抛 LLMSchemaError，BaseAgent 会捕获后给 LLM 一次自我修复机会。
        复合产物（如 CharacterDesigner 的 {characters,relationships}）应 override 此方法，
        逐项校验后把所有错误聚合到一个 LLMSchemaError 里抛出。
        """
        if self.schema_name:
            validate_or_raise(
                payload, self.schema_name, self.ctx.global_config.schemas_dir
            )

    # ─── 主流程 ───────────────────────────────────────────

    def run(self) -> AgentResult:
        sys_msg = self.build_system_message()
        user_msg = self.build_user_message()
        messages = []
        if sys_msg:
            messages.append(ChatMessage(role="system", content=sys_msg))
        messages.append(ChatMessage(role="user", content=user_msg))

        call_id = str(uuid.uuid4())
        meta = ChatMetadata(
            project_id=self.ctx.project.id,
            agent_id=self.agent_id,
            stage_id=self.stage_id,
            call_id=call_id,
        )
        response_format = ResponseFormat(
            kind="json_object" if self.response_kind == "json_object" else "text"
        )

        # 内部小重试：如果 schema 校验失败，最多再让 LLM 自我修复 1 次（spec/llm-contract.md 第五节）
        last_err: LLMSchemaError | None = None
        for attempt in range(2):
            resp = self.ctx.llm.chat(
                messages=messages,
                tier=self.tier,
                purpose=self.purpose,
                metadata=meta,
                response_format=response_format,
                temperature=0.7 if self.response_kind != "json_object" else 0.4,
                max_output_tokens=self.max_output_tokens,
                project_llm=self.ctx.project.raw.get("llm", {}),
            )

            # 显式诊断 token 截断
            if resp.finish_reason == "length":
                from ..errors import LLMError
                raise LLMError(
                    f"LLM 输出被 token 上限截断（max_output_tokens={self.max_output_tokens}）。"
                    f"输出 {resp.usage.output_tokens} tokens 已达上限，JSON 残缺。\n"
                    "修复建议：\n"
                    "  1. 在 project.json.llm.tiers 里给当前 tier 提高 max_output_tokens；\n"
                    "  2. 或在产物里减少元素（如减少 character 数量、缩短描述）；\n"
                    "  3. 或切到上下文 / 输出更长的 provider / 模型（如 Moonshot 128k）。",
                    raw={"finish_reason": "length", "output_tokens": resp.usage.output_tokens},
                )

            if self.response_kind == "text":
                # text 模式不做 JSON 校验
                return AgentResult(
                    payload={},
                    raw_content=resp.content,
                    model=resp.model,
                    usage_total_tokens=resp.usage.total_tokens,
                )

            try:
                payload = parse_json_from_llm(resp.content)
                payload = self.post_process(payload)
                self.validate_payload(payload)
                return AgentResult(
                    payload=payload,
                    raw_content=resp.content,
                    model=resp.model,
                    usage_total_tokens=resp.usage.total_tokens,
                )
            except LLMSchemaError as e:
                last_err = e
                # 给 LLM 一次自我修复机会
                if attempt == 0:
                    fix_msg = (
                        "你上一次的输出未通过 JSON Schema 校验。问题清单（共 "
                        f"{len(e.validation_errors or [])} 处）：\n"
                        + "\n".join(f"  - {x}" for x in (e.validation_errors or []))
                        + "\n\n请逐条修复：\n"
                        "1. `Additional properties are not allowed (... was unexpected)` "
                        "→ 你写了 schema 未声明的字段，必须删掉或合并到 `notes`；\n"
                        "2. `... is not of type 'array'` → 这个字段必须是 JSON 数组，"
                        "把逗号分隔的字符串拆成数组项；\n"
                        "3. `... is a required property` → 必填字段缺失，请补齐；\n"
                        "4. `... is not one of [...]` → 枚举值必须从给定列表中原样选择。\n\n"
                        "请重新输出完整、严格符合 schema 的 JSON 对象。\n"
                        "**只**输出 JSON 对象，不要任何额外文字、注释或围栏。"
                    )
                    messages.append(ChatMessage(role="assistant", content=resp.content))
                    messages.append(ChatMessage(role="user", content=fix_msg))
                    continue
                raise

        # 不会到这（上面要么 return 要么 raise）
        if last_err:
            raise last_err
        raise RuntimeError("Agent 内部状态异常")


def write_json(path: Path, payload: dict[str, Any]) -> None:
    """统一 JSON 落盘：UTF-8，缩进 2，不转义中文。"""
    import json
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
