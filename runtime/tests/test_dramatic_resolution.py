# 该文件由 Cursor 自动生成
"""戏剧结论簇：重复回应 / beat 越界。"""
from __future__ import annotations

from runtime.beat_chain import check_beat_hook_chain
from runtime.dramatic_resolution import (
    check_beat_scope_bleed,
    check_duplicate_resolution_across_scenes,
    find_resolution_clusters,
)


def test_finds_divorce_response() -> None:
    body = "他撕碎婚约，立下三年之约，莫欺少年穷。"
    assert "divorce_response" in find_resolution_clusters(body)


def test_scope_bleed_proposal_beat_writes_response() -> None:
    beat = {
        "id": "b2",
        "purpose": "纳兰嫣然当众提出解除婚约，萧战震怒。",
        "openingHook": "嫣然端坐议事厅。",
    }
    scene = {
        "id": "s2",
        "body": "萧炎撕毁婚约，三年之后上云岚宗。",
    }
    issues = check_beat_scope_bleed(scene, beat)
    assert any(i.get("ruleId") == "R-BEAT-SCOPE-BLEED-01" for i in issues)


def test_duplicate_response_across_scenes() -> None:
    scenes = [
        {"id": "s2", "beatId": "b2", "body": "萧炎立下三年之约。"},
        {"id": "s3", "beatId": "b3", "body": "他又重申三年之约，莫欺少年穷。"},
    ]
    issues = check_duplicate_resolution_across_scenes(scenes)
    assert any("三年之约" in i.get("message", "") or "回应" in i.get("message", "") for i in issues)


def test_beat_chain_flags_dual_response_purpose() -> None:
    beats = [
        {
            "id": "b2", "index": 2,
            "storyTime": "T1",
            "purpose": "萧炎拒收补偿，立下三年之约。",
            "closingHook": "撕毁婚约。",
        },
        {
            "id": "b3", "index": 3,
            "storyTime": "T2",
            "purpose": "萧炎立下三年之约，展现倔强。",
        },
    ]
    issues = check_beat_hook_chain(beats)
    assert any(i.get("ruleId") == "R-BEAT-RESOLUTION-DUP-01" for i in issues)
