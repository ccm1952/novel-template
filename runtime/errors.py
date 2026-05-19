# 该文件由 Cursor 自动生成
"""归一化错误类。

按 spec/llm-contract.md 第六节、spec/orchestrator/errors.md 的错误模型分类。
"""
from __future__ import annotations

from typing import Any


class NovelError(Exception):
    """所有 runtime 错误的基类。"""

    code: str = "UNKNOWN"
    retryable: bool = False

    def __init__(self, message: str, *, raw: Any | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.raw = raw

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "retryable": self.retryable,
            "raw": self.raw,
        }


# ─── LLM 调用相关 ───────────────────────────────────────────


class LLMError(NovelError):
    code = "LLM_UNKNOWN"


class LLMAuthError(LLMError):
    code = "LLM_AUTH"
    retryable = False


class LLMRateLimitError(LLMError):
    code = "LLM_RATE_LIMIT"
    retryable = True


class LLMTimeoutError(LLMError):
    code = "LLM_TIMEOUT"
    retryable = True


class LLMContentFilterError(LLMError):
    code = "LLM_CONTENT_FILTER"
    retryable = False

    def __init__(self, message: str, *, triggered_categories: list[str] | None = None,
                 raw: Any | None = None) -> None:
        super().__init__(message, raw=raw)
        self.triggered_categories = triggered_categories or []


class LLMParseError(LLMError):
    """LLM 返回内容无法被解析为预期形式（例如 JSON 解析失败）。"""
    code = "LLM_PARSE"
    retryable = True


class LLMSchemaError(LLMError):
    """LLM 返回的 JSON 解析成功但不符合 schema。"""
    code = "LLM_SCHEMA"
    retryable = True

    def __init__(self, message: str, *, validation_errors: list[str] | None = None,
                 raw: Any | None = None) -> None:
        super().__init__(message, raw=raw)
        self.validation_errors = validation_errors or []


# ─── 配置 / 流水线相关 ──────────────────────────────────────


class ConfigError(NovelError):
    code = "CONFIG_INVALID"


class ProviderNotConfiguredError(ConfigError):
    code = "PROVIDER_NOT_CONFIGURED"


class ProjectNotFoundError(NovelError):
    code = "PROJECT_NOT_FOUND"


class StageError(NovelError):
    code = "STAGE_FAILED"


class GateRejectedError(NovelError):
    """Gate 检查未通过。"""
    code = "GATE_REJECTED"

    def __init__(self, message: str, *, issues: list[dict[str, Any]] | None = None,
                 raw: Any | None = None) -> None:
        super().__init__(message, raw=raw)
        self.issues = issues or []


class HITLRequiredError(NovelError):
    """流水线需要人工介入（control signal，非真错误）。"""
    code = "HITL_REQUIRED"
    retryable = False
