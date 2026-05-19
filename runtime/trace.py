# 该文件由 Cursor 自动生成
"""LLM 调用审计 trace。

按 spec/llm-contract.md 第八节 + spec/orchestrator/trace.md：
- 默认 enabled=false（性能 + 隐私）
- enabled=true 时写到 <projectRoot>/trace/<date>/<agent>/<callId>.json
- 含完整 messages / response / usage / latency / model
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from .config import GlobalConfig, ProjectConfig
from .llm import ChatRequest, ChatResponse, LLMClient


class FileTracer:
    """把每次 LLM 调用写到 project_root/trace/<date>/<agent>/<callId>.json"""

    def __init__(self, project: ProjectConfig, *, redact_prompts: bool = False) -> None:
        self.project = project
        self.redact_prompts = redact_prompts

    def __call__(self, *, request: ChatRequest, response: ChatResponse, provider) -> None:
        date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        agent = request.metadata.agent_id or "unknown"
        out_dir = self.project.project_root / "trace" / date / agent
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f"{request.metadata.call_id}.json"

        record = {
            "callId": request.metadata.call_id,
            "agentId": request.metadata.agent_id,
            "stageId": request.metadata.stage_id,
            "projectId": request.metadata.project_id,
            "traceParentId": request.metadata.trace_parent_id,
            "tier": request.tier,
            "purpose": request.purpose,
            "provider": provider.id,
            "model": response.model,
            "latencyMs": response.latency_ms,
            "usage": {
                "promptTokens": response.usage.prompt_tokens,
                "outputTokens": response.usage.output_tokens,
                "totalTokens": response.usage.total_tokens,
            },
            "finishReason": response.finish_reason,
            "messages": (
                "(redacted)"
                if self.redact_prompts
                else [{"role": m.role, "content": m.content} for m in request.messages]
            ),
            "response": "(redacted)" if self.redact_prompts else response.content,
            "createdAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        out_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")


def install_tracer_if_enabled(
    llm_client: LLMClient,
    global_config: GlobalConfig,
    project: ProjectConfig,
) -> None:
    """根据 project + .env 决定是否注册 trace hook。"""
    project_trace = project.raw.get("trace", {})
    env_enabled = global_config.runtime.trace_enabled
    trace_enabled = project_trace.get("enabled", env_enabled)
    if not trace_enabled:
        return
    redact = bool(project_trace.get("redactPrompts", False))
    llm_client.register_trace_hook(FileTracer(project, redact_prompts=redact))
