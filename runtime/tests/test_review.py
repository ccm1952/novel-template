# 该文件由 Cursor 自动生成
"""HITL Review 相关单测。

覆盖：
- review_form.md 生成 / 解析 round-trip
- 三种 overallIntent 都能解析
- ReviewSession 状态机变化
- issues → RevisionBrief 转换正确
"""
from __future__ import annotations

import pytest

from runtime.stages import _session as session_mod
from runtime.stages.review_form import (
    parse_review_form,
    render_review_form,
)

# ─── 测试 fixtures ───────────────────────────────────────────


@pytest.fixture
def sample_gate() -> dict:
    return {
        "id": "gd-ch-ep01-test",
        "projectId": "001",
        "stage": "ai-validation",
        "scope": {"chapterId": "ch-ep01"},
        "pass": True,
        "score": {"overall": 0.83, "dimensions": {}, "rubricId": "style-fit"},
        "criticalCount": 0,
        "mustCount": 1,
        "shouldCount": 2,
        "niceCount": 1,
        "issues": [
            {
                "id": "iss-must1",
                "severity": "must",
                "category": "pacing",
                "ruleId": "internal-length-check",
                "message": "场景超字 179%",
                "suggestion": "精简",
                "location": {"type": "scene", "ref": "scene-ep01-03"},
            },
            {
                "id": "iss-should1",
                "severity": "should",
                "category": "style",
                "ruleId": "S-DIALOGUE-01",
                "message": "对白书面化",
                "suggestion": "口语化",
                "location": {"type": "scene", "ref": "scene-ep01-02"},
            },
            {
                "id": "iss-should2",
                "severity": "should",
                "category": "style",
                "ruleId": "S-STYLE-01",
                "message": "修辞密度偏低",
                "location": {"type": "scene", "ref": "scene-ep01-02"},
            },
            {
                "id": "iss-nice1",
                "severity": "nice",
                "category": "pacing",
                "ruleId": "internal-dialog-ratio",
                "message": "独白豁免",
                "location": {"type": "scene", "ref": "scene-ep01-01"},
            },
        ],
    }


@pytest.fixture
def sample_drafts() -> list[dict]:
    return [
        {"id": "scene-ep01-01", "wordCount": 626, "beatId": "beat-ch-ep01-01", "pov": "ch-001"},
        {"id": "scene-ep01-02", "wordCount": 680, "beatId": "beat-ch-ep01-02", "pov": "ch-001"},
        {"id": "scene-ep01-03", "wordCount": 1398, "beatId": "beat-ch-ep01-03", "pov": "ch-001"},
    ]


# ─── 模板生成 + 解析 round-trip ──────────────────────────────


def test_render_review_form_contains_key_sections(sample_gate, sample_drafts) -> None:
    text = render_review_form(
        project_id="001", chapter_id="ch-ep01",
        gate=sample_gate, scene_drafts=sample_drafts,
    )
    assert "章节审稿表 — ch-ep01" in text
    assert "overallIntent: accept" in text
    assert "overallIntent: request_revision" in text
    assert "overallIntent: abort" in text
    assert "iss-must1" not in text  # issue id 不暴露给人类，只看内容
    assert "internal-length-check" in text
    assert "scene-ep01-03" in text


def test_parse_default_template_returns_accept(sample_gate, sample_drafts) -> None:
    """默认模板（用户未改）应解析为 accept（第一行非注释）。"""
    text = render_review_form(
        project_id="001", chapter_id="ch-ep01",
        gate=sample_gate, scene_drafts=sample_drafts,
    )
    parsed = parse_review_form(text)
    assert parsed["overallIntent"] == "accept"
    # globalNote 为空（占位文本被识别）
    assert parsed["globalNote"] == ""


def test_parse_request_revision_with_note(sample_gate, sample_drafts) -> None:
    """模拟用户选了 request_revision 并写了备注。"""
    text = render_review_form(
        project_id="001", chapter_id="ch-ep01",
        gate=sample_gate, scene_drafts=sample_drafts,
    )
    # 用户把 accept 注释掉、解开 request_revision，把 note 填上
    modified = (
        text
        .replace("overallIntent: accept", "# overallIntent: accept")
        .replace("# overallIntent: request_revision", "overallIntent: request_revision")
        .replace(
            "（在此填写你的总体备注 / 修订方向 / 保留点。可以为空。）",
            "scene-ep01-03 写飞了，按 600 字目标重写；保留广播站伏笔。",
        )
    )
    parsed = parse_review_form(modified)
    assert parsed["overallIntent"] == "request_revision"
    assert "广播站伏笔" in parsed["globalNote"]


def test_parse_abort(sample_gate, sample_drafts) -> None:
    text = render_review_form(
        project_id="001", chapter_id="ch-ep01",
        gate=sample_gate, scene_drafts=sample_drafts,
    )
    modified = (
        text
        .replace("overallIntent: accept", "# overallIntent: accept")
        .replace("# overallIntent: abort", "overallIntent: abort")
    )
    parsed = parse_review_form(modified)
    assert parsed["overallIntent"] == "abort"


def test_parse_empty_raises() -> None:
    with pytest.raises(ValueError, match="为空"):
        parse_review_form("")


def test_parse_missing_intent_raises(sample_gate, sample_drafts) -> None:
    """所有 overallIntent 行都被注释掉 → 应抛错。"""
    text = render_review_form(
        project_id="001", chapter_id="ch-ep01",
        gate=sample_gate, scene_drafts=sample_drafts,
    )
    bad = text.replace("overallIntent: accept", "# overallIntent: accept")
    with pytest.raises(ValueError, match="overallIntent"):
        parse_review_form(bad)


# ─── ReviewSession 状态机 ────────────────────────────────────


def test_new_session_initial_state() -> None:
    s = session_mod.new_session(
        project_id="001", chapter_id="ch-ep01",
        initial_message="hello",
    )
    assert s["state"] == "AWAITING_HUMAN"
    assert s["discussionRoundCount"] == 0
    assert len(s["messages"]) == 1
    assert s["messages"][0]["role"] == "system"


def test_apply_accept_changes_state() -> None:
    s = session_mod.new_session(project_id="001", chapter_id="ch-ep01")
    session_mod.apply_human_action(s, kind="accept", author="alice", free_text="LGTM")
    assert s["state"] == "CONFIRMED"
    assert s["finalConfirmedBy"] == "alice"
    assert any(m.get("action") == "accept" for m in s["messages"])


def test_apply_request_revision_changes_state() -> None:
    s = session_mod.new_session(project_id="001", chapter_id="ch-ep01")
    session_mod.apply_human_action(
        s, kind="request_revision", author="alice", free_text="重写第三场",
    )
    assert s["state"] == "HUMAN_REQUESTED_REVISION"


def test_apply_invalid_kind_raises() -> None:
    s = session_mod.new_session(project_id="001", chapter_id="ch-ep01")
    with pytest.raises(ValueError):
        session_mod.apply_human_action(s, kind="lol")


# ─── issues → RevisionBrief ──────────────────────────────────


def test_issues_to_brief_filters_severity(sample_gate) -> None:
    """默认 severity_filter=critical/must/should，nice 应被丢弃。"""
    brief = session_mod.issues_to_revision_brief(
        project_id="001", chapter_id="ch-ep01",
        issues=sample_gate["issues"],
        global_note="备注", author="alice",
    )
    assert brief["projectId"] == "001"
    assert brief["chapterId"] == "ch-ep01"
    assert brief["overallIntent"] == "minor_fix"
    # 3 条 (must + should*2)，nice 被过滤
    assert len(brief["items"]) == 3
    assert all(it["severity"] in ("must", "should", "nice") for it in brief["items"])
    # linked issue ID 应包含被纳入的 3 条
    assert "iss-must1" in brief["linkedIssueIds"]
    assert "iss-nice1" not in brief["linkedIssueIds"]


def test_full_session_passes_schema(sample_gate, template_root) -> None:
    """端到端：模拟 review 完成后，ReviewSession 应通过 ReviewSession.schema.json 校验。"""
    from runtime.validators import validate_against

    s = session_mod.new_session(
        project_id="001", chapter_id="ch-ep01",
        initial_message="ai validation 通过",
        initial_issue_ids=[i["id"] for i in sample_gate["issues"]],
        initial_gate_id=sample_gate["id"],
        initial_draft_ids=["scene-ep01-01", "scene-ep01-02", "scene-ep01-03"],
    )
    session_mod.apply_human_action(
        s, kind="request_revision", author="alice",
        free_text="第三场重写。",
    )

    schemas_dir = template_root / "spec" / "schemas"
    errs = validate_against(s, "ReviewSession", schemas_dir)
    assert not errs, f"ReviewSession schema 校验失败：{errs}"


def test_full_brief_passes_schema(sample_gate, template_root) -> None:
    """端到端：转换出的 RevisionBrief 应通过 RevisionBrief.schema.json 校验。"""
    from runtime.validators import validate_against

    brief = session_mod.issues_to_revision_brief(
        project_id="001", chapter_id="ch-ep01",
        issues=sample_gate["issues"],
        global_note="第三场重写。", raw_text="第三场重写。",
        author="alice",
    )
    schemas_dir = template_root / "spec" / "schemas"
    errs = validate_against(brief, "RevisionBrief", schemas_dir)
    assert not errs, f"RevisionBrief schema 校验失败：{errs}"


def test_issues_to_brief_critical_maps_to_must(sample_gate) -> None:
    """critical 必须映射为 must（spec RevisionBriefItem.severity 不允许 critical）。"""
    issues = list(sample_gate["issues"])
    issues.append({
        "id": "iss-crit1",
        "severity": "critical",
        "category": "fact",
        "ruleId": "R-FACT-01",
        "message": "事实冲突",
        "location": {"type": "scene", "ref": "scene-ep01-02"},
    })
    brief = session_mod.issues_to_revision_brief(
        project_id="001", chapter_id="ch-ep01",
        issues=issues, author="alice",
    )
    crit_items = [it for it in brief["items"] if "事实冲突" in it.get("issue", "")]
    assert crit_items
    assert crit_items[0]["severity"] == "must"
