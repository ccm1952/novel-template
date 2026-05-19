# 该文件由 Cursor 自动生成
"""Anthropic Messages API 原生适配器。

参考：https://docs.anthropic.com/en/api/messages
"""
from __future__ import annotations

import json
import time
from typing import Any

import httpx

from ..config import ProviderConfig
from ..errors import (
    LLMAuthError,
    LLMContentFilterError,
    LLMError,
    LLMParseError,
    LLMRateLimitError,
    LLMTimeoutError,
)
from .base import (
    ChatRequest,
    ChatResponse,
    EmbedRequest,
    EmbedResponse,
    TokenUsage,
)

ANTHROPIC_API_VERSION = "2023-06-01"


class AnthropicAdapter:
    """Anthropic Messages API。"""

    provider_id = "anthropic"

    def __init__(self, *, timeout: int = 180, max_retries: int = 2) -> None:
        self.timeout = timeout
        self.max_retries = max_retries

    def chat(self, request: ChatRequest, provider: ProviderConfig) -> ChatResponse:
        # 抽出 system 消息（Anthropic 单独放 top-level）
        system_text = ""
        ms: list[dict[str, str]] = []
        for m in request.messages:
            if m.role == "system":
                system_text = (system_text + "\n\n" + m.content).strip() if system_text else m.content
            else:
                ms.append({"role": m.role, "content": m.content})

        if not ms:
            # Anthropic 要求至少一条非 system 消息
            ms = [{"role": "user", "content": "（无）"}]

        model = provider.models[request.tier]
        payload: dict[str, Any] = {
            "model": model,
            "messages": ms,
            "max_tokens": request.max_output_tokens or 4096,
        }
        if system_text:
            payload["system"] = system_text
        if request.temperature is not None:
            payload["temperature"] = request.temperature
        if request.top_p is not None:
            payload["top_p"] = request.top_p
        if request.stop:
            payload["stop_sequences"] = request.stop

        # Anthropic 暂不直接接受 OpenAI 风格 response_format。json 模式靠 prompt 引导 + 客户端二次校验。

        url = f"{provider.base_url.rstrip('/')}/v1/messages"
        headers = {
            "x-api-key": provider.api_key,
            "anthropic-version": ANTHROPIC_API_VERSION,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        started_at = time.monotonic()
        raw = self._post_json(url, headers, payload, trust_env=provider.use_proxy)
        latency_ms = int((time.monotonic() - started_at) * 1000)

        try:
            blocks = raw["content"] or []
            content = "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
            stop_reason = raw.get("stop_reason") or "end_turn"
        except (KeyError, TypeError) as e:
            raise LLMParseError(f"无法解析 Anthropic 响应：{e}", raw=raw) from e

        # finish_reason 规整
        fr_map = {
            "end_turn": "stop",
            "stop_sequence": "stop",
            "max_tokens": "length",
            "tool_use": "tool_call",
            "refusal": "content_filter",
        }
        fr = fr_map.get(stop_reason, "stop")

        usage_raw = raw.get("usage") or {}
        usage = TokenUsage(
            prompt_tokens=int(usage_raw.get("input_tokens", 0) or 0),
            output_tokens=int(usage_raw.get("output_tokens", 0) or 0),
            total_tokens=int(usage_raw.get("input_tokens", 0) or 0)
            + int(usage_raw.get("output_tokens", 0) or 0),
        )

        return ChatResponse(
            content=content,
            role="assistant",
            finish_reason=fr,  # type: ignore[arg-type]
            usage=usage,
            model=raw.get("model", model),
            latency_ms=latency_ms,
            raw=raw,
        )

    def embed(self, request: EmbedRequest, provider: ProviderConfig) -> EmbedResponse:
        # Anthropic 官方未提供 embeddings API。返回空向量并提示调用方降级。
        raise LLMError("Anthropic 不提供 embeddings；请用其他 provider 做向量检索。")

    def _post_json(
        self,
        url: str,
        headers: dict[str, str],
        payload: dict[str, Any],
        *,
        trust_env: bool = True,
    ) -> dict[str, Any]:
        try:
            with httpx.Client(timeout=self.timeout, trust_env=trust_env) as client:
                resp = client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException as e:
            raise LLMTimeoutError(f"LLM 调用超时：{e}", raw={"url": url}) from e
        except httpx.HTTPError as e:
            raise LLMError(f"LLM 网络错误：{e}", raw={"url": url}) from e

        if resp.status_code == 401:
            raise LLMAuthError(
                "LLM 认证失败（401）：检查 ANTHROPIC_API_KEY 是否正确。",
                raw=_safe_json(resp),
            )
        if resp.status_code == 429:
            raise LLMRateLimitError(
                "LLM 触发限流（429）：稍后重试或换 provider。", raw=_safe_json(resp)
            )
        if resp.status_code >= 500:
            raise LLMError(
                f"LLM 服务器错误（{resp.status_code}）：{resp.text[:200]}",
                raw=_safe_json(resp),
            )
        if resp.status_code >= 400:
            raw = _safe_json(resp)
            err_msg = _extract_err_msg(raw) or resp.text[:200]
            err_type = _extract_err_type(raw)
            if err_type and ("content" in err_type.lower() or "policy" in err_type.lower()):
                raise LLMContentFilterError(
                    f"LLM 内容审查拦截：{err_msg}",
                    triggered_categories=[err_type],
                    raw=raw,
                )
            raise LLMError(f"LLM 返回错误（{resp.status_code}）：{err_msg}", raw=raw)

        return _safe_json(resp) or {}


def _safe_json(resp: httpx.Response) -> dict[str, Any] | None:
    try:
        return resp.json()
    except (json.JSONDecodeError, ValueError):
        return None


def _extract_err_msg(raw: dict[str, Any] | None) -> str | None:
    if not raw:
        return None
    err = raw.get("error")
    if isinstance(err, dict):
        return err.get("message")
    return None


def _extract_err_type(raw: dict[str, Any] | None) -> str | None:
    if not raw:
        return None
    err = raw.get("error")
    if isinstance(err, dict):
        return err.get("type")
    return None
