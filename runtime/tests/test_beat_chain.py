# 该文件由 Cursor 自动生成
"""Beat 链校验。"""
from __future__ import annotations

from runtime.beat_chain import (
    build_hook_handoff_directive,
    check_beat_hook_chain,
    has_entry_action,
)


def test_detect_duplicate_entry_hooks() -> None:
    beats = [
        {
            "id": "b1", "index": 1,
            "storyTime": "斗气历2331-04-08T10:00:00",
            "closingHook": "萧炎从侧门步入厅中。",
            "purpose": "铺垫",
        },
        {
            "id": "b2", "index": 2,
            "storyTime": "斗气历2331-04-08T10:20:00",
            "openingHook": "萧炎走进议事厅，众人目光落在他身上。",
            "purpose": "对峙",
        },
    ]
    issues = check_beat_hook_chain(beats)
    assert any(i.get("ruleId") == "R-BEAT-HOOK-ENTRY-01" for i in issues)


def test_detect_time_skip_same_day() -> None:
    beats = [
        {
            "id": "b1", "index": 1,
            "storyTime": "斗气历2331-04-08T10:00:00",
            "closingHook": "信上写明三日后登门。",
            "purpose": "收信",
        },
        {
            "id": "b2", "index": 2,
            "storyTime": "斗气历2331-04-08T11:00:00",
            "openingHook": "纳兰嫣然端坐议事厅。",
            "purpose": "退婚",
        },
    ]
    issues = check_beat_hook_chain(beats)
    assert any(i.get("ruleId") == "R-BEAT-TIME-SKIP-01" for i in issues)


def test_hook_handoff_directive_for_entry() -> None:
    prev = {"closingHook": "萧炎步入议事厅。", "storyTime": "T1"}
    curr = {"openingHook": "萧炎走进厅中。", "storyTime": "T2"}
    text = build_hook_handoff_directive(prev, curr)
    assert "已在厅内" in text


def test_has_entry_action() -> None:
    assert has_entry_action("萧炎从侧门步入议事厅")
    assert not has_entry_action("纳兰嫣然端坐客位")
