# 该文件由 Cursor 自动生成
"""pytest 公共 fixture：mock LLM + 临时项目目录。"""
from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))


# ─── path helpers ──────────────────────────────────────────────


@pytest.fixture
def template_root() -> Path:
    """模板根目录（含 spec/ + pyproject.toml）。"""
    return REPO_ROOT


@pytest.fixture
def temp_project_root(tmp_path: Path, template_root: Path) -> Path:
    """临时 Project 根目录，含最小 project.json + 必要子目录。"""
    project_id = f"test-{uuid.uuid4().hex[:8]}"
    p = tmp_path / "my-novels" / project_id
    for sub in [
        "bible/characters",
        "bible/relationships",
        "chapters",
        "beats",
        "drafts",
        "manuscript",
        "state",
        "qa",
        "delivery",
    ]:
        (p / sub).mkdir(parents=True, exist_ok=True)
    pj = {
        "id": project_id,
        "title": "测试用项目",
        "language": "zh-CN",
        "genre": "校园群像",
        "targetWords": 7000,
        "lengthCategory": "short",
        "synopsis": "用于 runtime smoke test 的最小项目。",
        "createdAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "specVersion": "0.1.0",
        "templateRoot": str(template_root),
        "enabledExtensions": [
            "ext.character.base@^0.1.0",
            "ext.style.campus-fresh@^0.1.0",
        ],
        "rules": {"disable": [], "override": {}},
        "hitl": {"enabled": True, "granularity": "chapter"},
        "runtime": {
            "maxConcurrentLlmCalls": 1,
            "maxStageRetries": 0,
            "maxRevisionRounds": 1,
            "qaScoreThreshold": 0.8,
            "strictExtensions": False,
        },
        "style": "ext.style.campus-fresh",
    }
    (p / "project.json").write_text(json.dumps(pj, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


# ─── mock LLM ──────────────────────────────────────────────────


class MockResponses:
    """注入测试期望的 LLM 输出。

    用法：
        mock = MockResponses()
        mock.set("intake", {"id": "brief-1", ...})
        client = MockLLMClient(mock)
    """

    def __init__(self) -> None:
        self._by_purpose: dict[str, list[Any]] = {}

    def set(self, purpose: str, payload: dict[str, Any] | str) -> None:
        self._by_purpose.setdefault(purpose, []).append(payload)

    def pop(self, purpose: str) -> Any:
        if purpose not in self._by_purpose or not self._by_purpose[purpose]:
            available = {k: len(v) for k, v in self._by_purpose.items()}
            raise KeyError(
                f"没有为 purpose={purpose} 准备 mock response；当前 available={available}",
            )
        return self._by_purpose[purpose].pop(0)


class MockLLMClient:
    """实现 LLMClient 的最小子集，供 BaseAgent 调用。"""

    def __init__(self, responses: MockResponses) -> None:
        self.responses = responses
        self._trace_hooks: list = []

    def register_trace_hook(self, hook) -> None:
        self._trace_hooks.append(hook)

    def chat(self, *, messages, tier, purpose, metadata, **kwargs):
        from runtime.llm.base import ChatResponse, TokenUsage

        payload = self.responses.pop(purpose)
        if isinstance(payload, dict):
            content = json.dumps(payload, ensure_ascii=False)
        else:
            content = str(payload)
        resp = ChatResponse(
            content=content,
            role="assistant",
            finish_reason="stop",
            usage=TokenUsage(prompt_tokens=100, output_tokens=50, total_tokens=150),
            model="mock-model",
            latency_ms=1,
            raw={"mock": True},
        )
        for h in self._trace_hooks:
            try:
                h(request=None, response=resp, provider=None)
            except Exception:
                pass
        return resp

    def embed(self, **kwargs):
        from runtime.llm.base import EmbedResponse
        return EmbedResponse(vectors=[[0.0]], dim=1, model="mock", tokens=0)


@pytest.fixture
def mock_responses() -> MockResponses:
    return MockResponses()


@pytest.fixture
def mock_llm(mock_responses: MockResponses) -> MockLLMClient:
    return MockLLMClient(mock_responses)


# ─── env clean ─────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def isolate_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """阻止 .env 真正被读到测试里 / 阻止 trace 被开。"""
    for v in [
        "NOVEL_DEFAULT_PROVIDER",
        "NOVEL_TRACE_ENABLED",
        "NOVEL_HITL_MODE",
        "DEEPSEEK_API_KEY",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "QWEN_API_KEY",
        "ZHIPU_API_KEY",
        "MOONSHOT_API_KEY",
    ]:
        monkeypatch.delenv(v, raising=False)
    # 给一个最小 deepseek key 让 config 能 build 出 provider 对象
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-fake-key")
    monkeypatch.setenv("NOVEL_DEFAULT_PROVIDER", "deepseek")
