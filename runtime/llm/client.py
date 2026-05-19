# 该文件由 Cursor 自动生成
"""LLMClient：dispatch 入口。

职责：
- 按 (tier, purpose) 解析 ResolvedTarget
- 根据 provider.protocol 路由到 OpenAICompatAdapter / AnthropicAdapter
- 应用 tenacity 重试策略（仅对 retryable=True 的错误）
- 触发 trace 记录（如果开启）
"""
from __future__ import annotations

from typing import Any

from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from ..config import GlobalConfig, Tier
from ..errors import LLMError, NovelError
from .anthropic_native import AnthropicAdapter
from .base import (
    ChatMessage,
    ChatMetadata,
    ChatRequest,
    ChatResponse,
    EmbedRequest,
    EmbedResponse,
    ResponseFormat,
)
from .openai_compat import OpenAICompatAdapter
from .tier_map import resolve_tier


def _is_retryable(exc: BaseException) -> bool:
    return isinstance(exc, NovelError) and bool(getattr(exc, "retryable", False))


class LLMClient:
    """所有 Agent / Skill 用的统一 LLM 入口。"""

    def __init__(self, global_config: GlobalConfig) -> None:
        self.config = global_config
        self.openai_adapter = OpenAICompatAdapter(
            timeout=global_config.runtime.llm_timeout,
            max_retries=global_config.runtime.llm_max_retries,
        )
        self.anthropic_adapter = AnthropicAdapter(
            timeout=global_config.runtime.llm_timeout,
            max_retries=global_config.runtime.llm_max_retries,
        )
        self._trace_hooks: list = []  # 由 trace.py 注入

    def register_trace_hook(self, hook) -> None:
        self._trace_hooks.append(hook)

    # ─── chat ───────────────────────────────────────────────

    def chat(
        self,
        *,
        messages: list[ChatMessage],
        tier: Tier,
        purpose: str,
        metadata: ChatMetadata,
        temperature: float | None = 0.7,
        top_p: float | None = None,
        max_output_tokens: int | None = None,
        stop: list[str] | None = None,
        response_format: ResponseFormat | None = None,
        project_llm: dict[str, Any] | None = None,
    ) -> ChatResponse:
        request = ChatRequest(
            messages=messages,
            tier=tier,
            purpose=purpose,
            metadata=metadata,
            temperature=temperature,
            top_p=top_p,
            max_output_tokens=max_output_tokens,
            stop=stop,
            response_format=response_format or ResponseFormat(),
        )
        target = resolve_tier(
            self.config, tier=tier, purpose=purpose, project_llm=project_llm
        )

        # 覆盖 provider.models 让适配器拿到正确的 model（避免再次 lookup）
        # 这里直接构造一个临时 provider 配置，把 tier 对应的 model 替换为 target.model。
        provider = target.provider
        if provider.models[tier] != target.model:
            # tier-level model override
            patched_models = dict(provider.models)
            patched_models[tier] = target.model
            from dataclasses import replace
            provider = replace(provider, models=patched_models)

        response = self._chat_with_retry(request, provider)
        self._emit_trace(request=request, response=response, provider=provider)
        return response

    def _chat_with_retry(self, request: ChatRequest, provider) -> ChatResponse:
        max_attempts = self.config.runtime.llm_max_retries + 1

        @retry(
            stop=stop_after_attempt(max_attempts),
            wait=wait_exponential(multiplier=1, min=1, max=20),
            retry=retry_if_exception(_is_retryable),
            reraise=True,
        )
        def _call() -> ChatResponse:
            if provider.protocol == "anthropic":
                return self.anthropic_adapter.chat(request, provider)
            return self.openai_adapter.chat(request, provider)

        return _call()

    # ─── embed ──────────────────────────────────────────────

    def embed(
        self,
        *,
        texts: list[str],
        purpose: str = "general",
        project_id: str = "",
        provider_id: str | None = None,
    ) -> EmbedResponse:
        if provider_id and provider_id in self.config.providers:
            provider = self.config.get_provider_or_raise(provider_id)  # type: ignore[arg-type]
        else:
            # Anthropic 不提供 embed；优先 OpenAI 兼容
            chosen = None
            for cfg in self.config.get_configured_providers():
                if cfg.protocol == "openai_compat":
                    chosen = cfg
                    break
            if chosen is None:
                raise LLMError("没有可用的 openai_compat provider 用于 embeddings。")
            provider = chosen

        req = EmbedRequest(texts=texts, purpose=purpose, project_id=project_id)
        if provider.protocol == "anthropic":
            return self.anthropic_adapter.embed(req, provider)
        return self.openai_adapter.embed(req, provider)

    # ─── trace ──────────────────────────────────────────────

    def _emit_trace(self, *, request: ChatRequest, response: ChatResponse, provider) -> None:
        for hook in self._trace_hooks:
            try:
                hook(request=request, response=response, provider=provider)
            except Exception:
                pass  # trace 失败不影响主流程
