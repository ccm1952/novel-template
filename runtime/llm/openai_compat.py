# 该文件由 Cursor 自动生成
"""OpenAI 兼容协议适配器。

覆盖 OpenAI / DeepSeek / 通义 Qwen / 智谱 GLM / Moonshot Kimi，以及任何
暴露 OpenAI 兼容接口的服务（OpenRouter / SiliconFlow / Ollama / LM Studio / vLLM 等）。

使用 httpx 直接调用 REST，避免对 openai-python SDK 的强依赖（不同 provider
在 SDK 边角处行为微妙不同；REST 直调更可控）。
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
    ResponseFormat,
    TokenUsage,
)


class OpenAICompatAdapter:
    """走 OpenAI Chat Completions / Embeddings 协议。"""

    provider_id = "openai_compat"

    def __init__(self, *, timeout: int = 180, max_retries: int = 2) -> None:
        self.timeout = timeout
        self.max_retries = max_retries

    # ─── chat ───────────────────────────────────────────────

    def chat(self, request: ChatRequest, provider: ProviderConfig) -> ChatResponse:
        payload = self._build_chat_payload(request, provider)
        url = f"{provider.base_url.rstrip('/')}/chat/completions"
        headers = self._build_headers(provider)

        started_at = time.monotonic()
        raw = self._post_json(url, headers, payload, trust_env=provider.use_proxy)
        latency_ms = int((time.monotonic() - started_at) * 1000)

        try:
            choice = raw["choices"][0]
            content = choice["message"]["content"] or ""
            finish_reason = choice.get("finish_reason", "stop")
        except (KeyError, IndexError, TypeError) as e:
            raise LLMParseError(f"无法解析 OpenAI 兼容响应：{e}", raw=raw) from e

        usage_raw = raw.get("usage") or {}
        usage = TokenUsage(
            prompt_tokens=int(usage_raw.get("prompt_tokens", 0) or 0),
            output_tokens=int(usage_raw.get("completion_tokens", 0) or 0),
            total_tokens=int(usage_raw.get("total_tokens", 0) or 0),
        )

        # finish_reason 规整
        fr = finish_reason
        if fr not in ("stop", "length", "content_filter", "tool_call", "error"):
            fr = "stop" if fr == "function_call" else "error"

        return ChatResponse(
            content=content,
            role="assistant",
            finish_reason=fr,  # type: ignore[arg-type]
            usage=usage,
            model=raw.get("model", payload["model"]),
            latency_ms=latency_ms,
            raw=raw,
        )

    def _build_chat_payload(self, request: ChatRequest, provider: ProviderConfig) -> dict[str, Any]:
        model = provider.models[request.tier]
        payload: dict[str, Any] = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
        }
        if request.temperature is not None:
            payload["temperature"] = request.temperature
        if request.top_p is not None:
            payload["top_p"] = request.top_p
        if request.max_output_tokens is not None:
            payload["max_tokens"] = request.max_output_tokens
        if request.stop:
            payload["stop"] = request.stop
        rf = self._map_response_format(request.response_format)
        if rf is not None:
            payload["response_format"] = rf
        return payload

    @staticmethod
    def _map_response_format(rf: ResponseFormat) -> dict[str, Any] | None:
        if rf.kind == "text":
            return None
        if rf.kind == "json_object":
            return {"type": "json_object"}
        if rf.kind == "json_schema":
            # OpenAI 与多数兼容厂商支持的最小公约数：先用 json_object 引导，
            # schema 由调用方在 system prompt 里附 + 客户端二次校验（spec/llm-contract.md 第五节）。
            return {"type": "json_object"}
        return None

    # ─── embed ──────────────────────────────────────────────

    def embed(self, request: EmbedRequest, provider: ProviderConfig) -> EmbedResponse:
        url = f"{provider.base_url.rstrip('/')}/embeddings"
        headers = self._build_headers(provider)
        payload = {
            "model": request.model if request.model != "default" else "text-embedding-3-small",
            "input": request.texts,
        }
        raw = self._post_json(url, headers, payload, trust_env=provider.use_proxy)
        try:
            vectors = [item["embedding"] for item in raw["data"]]
        except (KeyError, IndexError, TypeError) as e:
            raise LLMParseError(f"无法解析 embeddings 响应：{e}", raw=raw) from e
        dim = len(vectors[0]) if vectors else 0
        return EmbedResponse(
            vectors=vectors,
            dim=dim,
            model=raw.get("model", payload["model"]),
            tokens=int(raw.get("usage", {}).get("total_tokens", 0) or 0),
        )

    # ─── HTTP 调用 + 错误归一化 ────────────────────────────

    @staticmethod
    def _build_headers(provider: ProviderConfig) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {provider.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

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

        if resp.status_code == 401 or resp.status_code == 403:
            raise LLMAuthError(
                f"LLM 认证失败（{resp.status_code}）：检查 API key 是否正确。",
                raw=_safe_json(resp),
            )
        if resp.status_code == 429:
            raise LLMRateLimitError(
                "LLM 触发限流（429）：稍后重试或换 provider。",
                raw=_safe_json(resp),
            )
        if resp.status_code >= 500:
            raise LLMError(
                f"LLM 服务器错误（{resp.status_code}）：{resp.text[:200]}",
                raw=_safe_json(resp),
            )
        if resp.status_code >= 400:
            # 解析厂商错误体；优先识别 content filter
            raw = _safe_json(resp)
            err_msg = _extract_err_msg(raw) or resp.text[:200]
            err_type = _extract_err_type(raw)
            if err_type and "content" in err_type.lower():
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
    if isinstance(err, str):
        return err
    return raw.get("message")


def _extract_err_type(raw: dict[str, Any] | None) -> str | None:
    if not raw:
        return None
    err = raw.get("error")
    if isinstance(err, dict):
        return err.get("type") or err.get("code")
    return None
