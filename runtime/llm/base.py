# 该文件由 Cursor 自动生成
"""LLM 调用的契约类型。

字段与含义严格对齐 spec/llm-contract.md 第二节、第三节、第五节。
所有 provider 适配器必须按这些类型签名实现。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from ..config import ProviderConfig, Tier

Role = Literal["system", "user", "assistant"]
ResponseKind = Literal["text", "json_object", "json_schema"]
FinishReason = Literal["stop", "length", "content_filter", "tool_call", "error"]


@dataclass
class ChatMessage:
    role: Role
    content: str


@dataclass
class ResponseFormat:
    """与 spec/llm-contract.md 第二节对齐。

    - kind=text          → 自由文本
    - kind=json_object   → 要求纯 JSON，但无 schema 约束
    - kind=json_schema   → 要求严格符合 schema；调用方做二次校验
    """
    kind: ResponseKind = "text"
    schema: dict[str, Any] | None = None


@dataclass
class ChatMetadata:
    project_id: str
    agent_id: str
    stage_id: str
    call_id: str
    trace_parent_id: str | None = None


@dataclass
class ChatRequest:
    messages: list[ChatMessage]
    tier: Tier
    purpose: str
    metadata: ChatMetadata
    temperature: float | None = 0.7
    top_p: float | None = None
    max_output_tokens: int | None = None
    stop: list[str] | None = None
    response_format: ResponseFormat = field(default_factory=ResponseFormat)
    stream: bool = False


@dataclass
class TokenUsage:
    prompt_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


@dataclass
class ChatResponse:
    content: str
    role: Role = "assistant"
    finish_reason: FinishReason = "stop"
    usage: TokenUsage = field(default_factory=TokenUsage)
    model: str = ""
    latency_ms: int = 0
    raw: dict[str, Any] | None = None


@dataclass
class ChatChunk:
    delta: str
    finish_reason: FinishReason | None = None
    usage: TokenUsage | None = None


# ─── Embed ────────────────────────────────────────────────


@dataclass
class EmbedRequest:
    texts: list[str]
    model: str = "default"
    purpose: str = "general"
    project_id: str = ""


@dataclass
class EmbedResponse:
    vectors: list[list[float]]
    dim: int
    model: str
    tokens: int = 0


# ─── 适配器协议 ──────────────────────────────────────────


class LLMAdapter(Protocol):
    """所有 provider 适配器都要实现该协议。"""

    provider_id: str

    def chat(self, request: ChatRequest, provider: ProviderConfig) -> ChatResponse: ...

    def embed(self, request: EmbedRequest, provider: ProviderConfig) -> EmbedResponse: ...
