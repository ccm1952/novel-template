# 该文件由 Cursor 自动生成
"""LLM 抽象层。

严格按 spec/llm-contract.md 第二节定义 ChatRequest / ChatResponse 形态。
两种适配协议：
- openai_compat：覆盖 OpenAI / DeepSeek / Qwen / 智谱 / Moonshot 等
- anthropic：Claude 原生

LLMClient 是 dispatch 入口：按 provider_id × tier 选适配器。
"""
from __future__ import annotations

from .base import (
    ChatChunk,
    ChatMessage,
    ChatMetadata,
    ChatRequest,
    ChatResponse,
    EmbedRequest,
    EmbedResponse,
    LLMAdapter,
    ResponseFormat,
)
from .client import LLMClient

__all__ = [
    "ChatChunk",
    "ChatMessage",
    "ChatMetadata",
    "ChatRequest",
    "ChatResponse",
    "EmbedRequest",
    "EmbedResponse",
    "LLMAdapter",
    "LLMClient",
    "ResponseFormat",
]
