# 该文件由 Cursor 自动生成
"""Revision Stage 单测。

覆盖：
- _decide_granularity 规则（auto / 显式覆盖）
- _resolve_scene_id 各种 ref 形式
- ReviserAgent.post_process 强制约束（id / chapterId / beatId 保留 + draftVersion+1）
"""
from __future__ import annotations

import pytest

from runtime.agents.reviser import ReviserAgent
from runtime.stages.revision import (
    SCENE_REWRITE_THRESHOLD,
    _decide_granularity,
    _resolve_scene_id,
)

# ─── _decide_granularity ─────────────────────────────────────


def test_granularity_explicit_override_minor() -> None:
    assert _decide_granularity(
        mode="minor_fix", overall_intent="rewrite",
        items=[{"severity": "must"}] * 10,
    ) == "minor_fix"


def test_granularity_explicit_override_scene_rewrite() -> None:
    assert _decide_granularity(
        mode="scene_rewrite", overall_intent="minor_fix",
        items=[],
    ) == "scene_rewrite"


def test_granularity_auto_intent_rewrite() -> None:
    assert _decide_granularity(
        mode="auto", overall_intent="rewrite",
        items=[{"severity": "should"}],
    ) == "scene_rewrite"


def test_granularity_auto_few_items_minor() -> None:
    """auto + 1 个 must + 0 个 should → minor_fix。"""
    items = [{"severity": "must"}]
    assert _decide_granularity(
        mode="auto", overall_intent="minor_fix", items=items,
    ) == "minor_fix"


def test_granularity_auto_threshold_rewrite() -> None:
    """auto + 3 个 must/should → scene_rewrite。"""
    items = [{"severity": "should"}] * SCENE_REWRITE_THRESHOLD
    assert _decide_granularity(
        mode="auto", overall_intent="minor_fix", items=items,
    ) == "scene_rewrite"


def test_granularity_auto_must_count_triggers_rewrite() -> None:
    """auto + 2 个 must（即使 should 不够阈值）→ scene_rewrite。"""
    items = [{"severity": "must"}, {"severity": "must"}, {"severity": "nice"}]
    assert _decide_granularity(
        mode="auto", overall_intent="minor_fix", items=items,
    ) == "scene_rewrite"


# ─── _resolve_scene_id ───────────────────────────────────────


@pytest.fixture
def drafts_index() -> dict:
    return {
        "scene-ep01-01": {"id": "scene-ep01-01"},
        "scene-ep01-02": {"id": "scene-ep01-02"},
        "scene-ep01-03": {"id": "scene-ep01-03"},
    }


def test_resolve_scene_id_direct(drafts_index) -> None:
    item = {"target": {"type": "scene", "ref": "scene-ep01-02"}}
    assert _resolve_scene_id(item, drafts_index) == "scene-ep01-02"


def test_resolve_scene_id_with_paragraph(drafts_index) -> None:
    item = {"target": {"type": "paragraph", "ref": "scene-ep01-02:para-7"}}
    assert _resolve_scene_id(item, drafts_index) == "scene-ep01-02"


def test_resolve_scene_id_with_line(drafts_index) -> None:
    item = {"target": {"type": "line", "ref": "scene-ep01-03:line-12"}}
    assert _resolve_scene_id(item, drafts_index) == "scene-ep01-03"


def test_resolve_scene_id_unknown_returns_none(drafts_index) -> None:
    item = {"target": {"type": "scene", "ref": "scene-ep99-99"}}
    assert _resolve_scene_id(item, drafts_index) is None


def test_resolve_scene_id_empty_returns_none(drafts_index) -> None:
    assert _resolve_scene_id({}, drafts_index) is None
    assert _resolve_scene_id({"target": {}}, drafts_index) is None


# ─── ReviserAgent.post_process ───────────────────────────────


def _make_ctx(template_root, mock_llm, *, prev_draft, extra_extra):
    from runtime.agents import AgentContext
    from runtime.config import GlobalConfig, ProjectConfig, RuntimeOptions

    project_root = template_root / "my-novels" / "_test_reviser_pp"
    project_root.mkdir(parents=True, exist_ok=True)
    project = ProjectConfig(
        id="001", title="x", language="zh-CN",
        project_root=project_root, raw={"lengthCategory": "short"},
    )
    gcfg = GlobalConfig(
        template_root=template_root,
        providers={},
        default_provider="deepseek",
        runtime=RuntimeOptions(),
    )
    return AgentContext(
        project=project, global_config=gcfg, llm=mock_llm,
        extra={
            "previousDraft": prev_draft,
            "revisionBriefIds": ["rb-test-001"],
            "relevantItems": [],
            "granularity": "minor_fix",
            "beat": {"expectedWords": 200},
            "styleProfile": {},
            "worldSnapshot": {},
            "worldSetting": {},
            "relevantCharacters": [],
            **extra_extra,
        },
    )


def test_reviser_validate_payload_rejects_word_count_explosion(
    template_root, mock_llm,
) -> None:
    """Bug 1 修复测试：minor_fix 粒度下字数翻倍应被拒。
    复现真实问题：scene-ep01-02 从 680 字飞到 1254（+84%）。
    """
    from runtime.agents.reviser import ReviserAgent
    from runtime.errors import LLMSchemaError

    prev = {"id": "scene-ep01-02", "wordCount": 680}
    ctx = _make_ctx(
        template_root, mock_llm,
        prev_draft=prev,
        extra_extra={"granularity": "minor_fix"},
    )
    agent = ReviserAgent(ctx)
    payload = {
        "id": "scene-ep01-02",
        "projectId": "001",
        "chapterId": "ch-ep01",
        "beatId": "beat-ch-ep01-02",
        "draftVersion": 2,
        "status": "DRAFT",
        "body": "x" * 1254,
        "wordCount": 1254,
        "generatedAt": "2026-01-01T00:00:00Z",
    }
    with pytest.raises(LLMSchemaError, match="minor_fix 字数偏离"):
        agent.validate_payload(payload)


def test_reviser_validate_payload_accepts_within_minor_fix_tolerance(
    template_root, mock_llm,
) -> None:
    """minor_fix 下 ±25% 之内的字数波动应被接受。"""
    from runtime.agents.reviser import ReviserAgent

    prev = {"id": "scene-ep01-02", "wordCount": 680}
    ctx = _make_ctx(
        template_root, mock_llm,
        prev_draft=prev,
        extra_extra={"granularity": "minor_fix"},
    )
    agent = ReviserAgent(ctx)
    # 712 字（来自真实 scene-ep01-01 修订结果，+4.7%）应通过
    payload = {
        "id": "scene-ep01-02",
        "projectId": "001",
        "chapterId": "ch-ep01",
        "beatId": "beat-ch-ep01-02",
        "draftVersion": 2,
        "status": "DRAFT",
        "body": "x" * 712,
        "wordCount": 712,
        "generatedAt": "2026-01-01T00:00:00Z",
    }
    agent.validate_payload(payload)  # 不应抛错


def test_reviser_validate_payload_rejects_scene_rewrite_overshoot(
    template_root, mock_llm,
) -> None:
    """scene_rewrite 粒度下，超出 beat.expectedWords ±30% 应被拒。
    复现真实问题：scene-ep01-03 1120 字 vs 预期 500（+124%）。
    """
    from runtime.agents.reviser import ReviserAgent
    from runtime.errors import LLMSchemaError

    prev = {"id": "scene-ep01-03", "wordCount": 1398}
    ctx = _make_ctx(
        template_root, mock_llm,
        prev_draft=prev,
        extra_extra={
            "granularity": "scene_rewrite",
            "beat": {"expectedWords": 500},
        },
    )
    agent = ReviserAgent(ctx)
    payload = {
        "id": "scene-ep01-03",
        "projectId": "001",
        "chapterId": "ch-ep01",
        "beatId": "beat-ch-ep01-03",
        "draftVersion": 2,
        "status": "DRAFT",
        "body": "x" * 1120,
        "wordCount": 1120,
        "generatedAt": "2026-01-01T00:00:00Z",
    }
    with pytest.raises(LLMSchemaError, match="scene_rewrite 字数偏离"):
        agent.validate_payload(payload)


def test_reviser_post_process_locks_identity_and_bumps_version(
    template_root, mock_llm, monkeypatch,
) -> None:
    """ReviserAgent.post_process 必须：
    - 把 id / chapterId / beatId 强制锁回旧版（即使 LLM 试图改）；
    - draftVersion = 旧版 + 1；
    - status = DRAFT；
    - previousVersionId 指回旧版；
    - revisionBriefIds 含传入的 brief id；
    - wordCount 按 body 重新算；
    - generatedBy.model 被清掉（不让 LLM 自填）。
    """
    from runtime.agents import AgentContext
    from runtime.config import GlobalConfig, ProjectConfig, RuntimeOptions

    prev_draft = {
        "id": "scene-ep01-02",
        "projectId": "001",
        "chapterId": "ch-ep01",
        "beatId": "beat-ch-ep01-02",
        "draftVersion": 1,
        "status": "DRAFT",
        "body": "原版正文" * 50,
        "wordCount": 200,
        "generatedAt": "2026-01-01T00:00:00Z",
    }
    # LLM 输出（模拟坏 LLM：试图改 id / chapterId / beatId + 自填 model）
    bad_output = {
        "id": "scene-ep99-99",  # 篡改！
        "projectId": "001",
        "chapterId": "ch-ep99",  # 篡改！
        "beatId": "beat-bad",  # 篡改！
        "draftVersion": 1,  # LLM 自填，应被 runtime 覆写为 2
        "status": "AI_VALIDATED",  # LLM 自填，应被强制 DRAFT
        "body": "新版正文 " * 40,
        "wordCount": 99999,
        "generatedAt": "2099-01-01T00:00:00Z",
        "generatedBy": {"agentId": "scene-writer", "model": "gpt-4"},  # 都该被覆写
    }
    project_root = template_root / "my-novels" / "_test_reviser_pp"
    project_root.mkdir(parents=True, exist_ok=True)
    project = ProjectConfig(
        id="001", title="x", language="zh-CN",
        project_root=project_root,
        raw={"lengthCategory": "short"},
    )
    gcfg = GlobalConfig(
        template_root=template_root,
        providers={},
        default_provider="deepseek",
        runtime=RuntimeOptions(),
    )
    ctx = AgentContext(
        project=project, global_config=gcfg, llm=mock_llm,
        extra={
            "previousDraft": prev_draft,
            "revisionBriefIds": ["rb-test-001"],
            "relevantItems": [],
            "granularity": "minor_fix",
            "beat": {"expectedWords": 200},
            "styleProfile": {},
            "worldSnapshot": {},
            "worldSetting": {},
            "relevantCharacters": [],
        },
    )

    agent = ReviserAgent(ctx)
    new = agent.post_process(dict(bad_output))

    # 身份锁定
    assert new["id"] == "scene-ep01-02"
    assert new["chapterId"] == "ch-ep01"
    assert new["beatId"] == "beat-ch-ep01-02"
    # 版本递增
    assert new["draftVersion"] == 2
    # 状态强制
    assert new["status"] == "DRAFT"
    # previousVersionId
    assert new["previousVersionId"] == "scene-ep01-02:v1"
    # brief id 注入
    assert "rb-test-001" in new["revisionBriefIds"]
    # generatedBy 清理
    assert new["generatedBy"]["agentId"] == "reviser"
    assert "model" not in new["generatedBy"]
    # wordCount 重新算（不应是 LLM 给的 99999）
    assert new["wordCount"] < 1000
    # 清理临时目录
    import shutil
    shutil.rmtree(project_root, ignore_errors=True)
