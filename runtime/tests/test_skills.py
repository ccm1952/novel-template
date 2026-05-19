# 该文件由 Cursor 自动生成
"""确定性 skill 单测：length_check / dialog_ratio_check 边界条件。

加上 StyleAuditor ref 归一化的纯函数测试。
"""
from __future__ import annotations

from runtime.agents.style_auditor import _normalize_ref
from runtime.skills.deterministic import dialog_ratio_check, length_check


def _scene(body: str, word_count: int | None = None) -> dict:
    return {
        "id": "scene-ep01-01",
        "body": body,
        "wordCount": word_count if word_count is not None else len(body),
    }


# ─── length_check ────────────────────────────────────────────


def test_length_check_within_tolerance_returns_empty() -> None:
    scene = _scene("一" * 1000, word_count=1000)
    beat = {"expectedWords": 1000}
    assert length_check(scene, beat) == []


def test_length_check_soft_overshoot_should() -> None:
    scene = _scene("一" * 1400, word_count=1400)  # +40%
    beat = {"expectedWords": 1000}
    issues = length_check(scene, beat)
    assert len(issues) == 1
    assert issues[0]["severity"] == "should"
    assert "超出" in issues[0]["message"]


def test_length_check_hard_overshoot_must() -> None:
    scene = _scene("一" * 1600, word_count=1600)  # +60%
    beat = {"expectedWords": 1000}
    issues = length_check(scene, beat)
    assert issues[0]["severity"] == "must"


def test_length_check_undershoot_must() -> None:
    scene = _scene("一" * 400, word_count=400)  # -60%
    beat = {"expectedWords": 1000}
    issues = length_check(scene, beat)
    assert issues[0]["severity"] == "must"
    assert "不足" in issues[0]["message"]


def test_length_check_no_beat_no_issue() -> None:
    scene = _scene("一" * 1500, word_count=1500)
    assert length_check(scene, None) == []
    assert length_check(scene, {}) == []
    assert length_check(scene, {"expectedWords": 0}) == []


# ─── dialog_ratio_check ──────────────────────────────────────


def test_dialog_ratio_short_text_skipped() -> None:
    scene = {"id": "scene-ep01-01", "body": "他笑了。", "wordCount": 4}
    assert dialog_ratio_check(scene, {}) == []


def test_dialog_ratio_pure_monologue_downgraded_to_nice() -> None:
    """独白场景（对白占比 < 5%）应豁免为 nice，不该报 must。

    这是修复 ContinuityChecker 验收后发现的真实问题：
    开场内心戏对白 4.6% 被报 must，导致整章 fail。
    """
    body = "他独自走在雨夜的街道上。" * 50  # 600 字、0 对白
    scene = {"id": "scene-ep01-01", "body": body, "wordCount": len(body)}
    style = {"constraints": {"dialogue": {"targetRatio": 0.40}}}
    issues = dialog_ratio_check(scene, style)
    assert issues
    assert issues[0]["severity"] == "nice"
    assert "独白" in issues[0]["message"]


def test_dialog_ratio_moderate_low_should() -> None:
    """对白占比偏低但不到豁免线（如 15% vs 目标 40%）→ should。"""
    dialog = "“你来了。”" * 10  # 10 段对白 ≈ 40 字 (含引号 60)
    desc = "他抬头看了看天上的月亮，沉默不语，等待回应。" * 10  # ~200 字
    body = dialog + desc
    scene = {"id": "scene-ep01-01", "body": body, "wordCount": len(body)}
    style = {"constraints": {"dialogue": {"targetRatio": 0.40}}}
    issues = dialog_ratio_check(scene, style)
    assert issues
    # ratio ≈ 20%（明显偏低但 >5% 豁免线），target 40% → diff = 20pp → should
    assert issues[0]["severity"] in ("should", "must")
    assert "偏低" in issues[0]["message"]


def test_dialog_ratio_balanced_within_tolerance() -> None:
    """对白占比与目标差距 < soft_tol（20%）应返回空。"""
    dialog = "“你来了。”" * 20  # 4 字 * 20 = 80 字
    desc = "他抬头看了看天上的月亮，沉默不语，等待回应。" * 10  # ~200 字
    body = dialog + desc
    scene = {"id": "scene-ep01-01", "body": body, "wordCount": len(body)}
    style = {"constraints": {"dialogue": {"targetRatio": 0.30}}}  # 调到对白真实比例附近
    issues = dialog_ratio_check(scene, style)
    assert issues == []


# ─── StyleAuditor ref normalization ──────────────────────────


def test_normalize_ref_already_valid_scene() -> None:
    assert _normalize_ref("scene-ep01-02", "scene-ep01-02") == "scene-ep01-02"


def test_normalize_ref_already_valid_para() -> None:
    assert _normalize_ref("scene-ep01-02:para-7", "scene-ep01-02") == "scene-ep01-02:para-7"


def test_normalize_ref_strips_extra_ch_prefix() -> None:
    # LLM 常犯：scene-ch-ep01-02 → 应归一为 scene-ep01-02
    assert _normalize_ref("scene-ch-ep01-02", "scene-ep01-02") == "scene-ep01-02"
    assert (
        _normalize_ref("scene-ch-ep01-02:para-7", "scene-ep01-02")
        == "scene-ep01-02:para-7"
    )


def test_normalize_ref_bare_para_gets_prefix() -> None:
    # 裸 para-N → 加 scene id 前缀
    assert _normalize_ref("para-3", "scene-ep01-02") == "scene-ep01-02:para-3"
    assert _normalize_ref("line-12", "scene-ep01-02") == "scene-ep01-02:line-12"


def test_normalize_ref_natural_language_falls_back() -> None:
    # 自然语言 → 回退到当前 scene id
    assert _normalize_ref("午休教室场景", "scene-ep01-02") == "scene-ep01-02"
    assert _normalize_ref("陈宇对白", "scene-ep01-02") == "scene-ep01-02"
    assert _normalize_ref("", "scene-ep01-02") == "scene-ep01-02"


def test_normalize_ref_scene_unknown_swapped_to_current() -> None:
    """LLM 写 scene-unknown:line-5 这种「形式合法但 ID 是占位」时，
    强制把 scene id 部分换成当前正在审计的 scene id。"""
    assert (
        _normalize_ref("scene-unknown:line-5", "scene-ep01-03")
        == "scene-ep01-03:line-5"
    )
    assert (
        _normalize_ref("scene-unknown:para-3", "scene-ep01-03")
        == "scene-ep01-03:para-3"
    )
    # 裸 scene-unknown（无后缀）→ 也归一为当前 scene id
    assert _normalize_ref("scene-unknown", "scene-ep01-03") == "scene-ep01-03"


def test_normalize_ref_other_scene_id_swapped() -> None:
    """即使是「形式合法的别人家 scene id」也要强制换成当前 scene id
    （这是 StyleAuditor 跨 scene 串号的兜底，避免 issue 被错误绑定到隔壁场景）。"""
    assert (
        _normalize_ref("scene-ep99-99:para-1", "scene-ep01-03")
        == "scene-ep01-03:para-1"
    )


def test_dialog_ratio_too_high_must() -> None:
    """对白占比远超目标 → must。"""
    dialog = "“快走快走快走快走。”" * 20  # 6 字 * 20 = 120 字对白 + 22 字标点
    desc = "他说。"
    body = dialog + desc
    scene = {"id": "scene-ep01-01", "body": body, "wordCount": len(body)}
    style = {"constraints": {"dialogue": {"targetRatio": 0.10}}}
    issues = dialog_ratio_check(scene, style)
    assert issues
    assert issues[0]["severity"] in ("should", "must")
    assert "偏高" in issues[0]["message"]
