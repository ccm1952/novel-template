# 该文件由 Cursor 自动生成
"""章内场景链：上下文构建与连续性校验。"""
from __future__ import annotations

from runtime.scene_chain import (
    build_beat_boundary_block,
    detect_completed_events,
    excerpt_tail,
    format_prior_scenes_block,
    summarize_scene_for_chain,
)
from runtime.skills.intra_chapter_continuity import check_intra_chapter_continuity
from runtime.skills.intra_chapter_continuity import check_intra_chapter_continuity


def test_excerpt_tail_truncates() -> None:
    long = "甲" * 1000
    tail = excerpt_tail(long, max_chars=100)
    assert tail.startswith("…")
    assert len(tail) == 101


def test_beat_boundary_includes_hooks() -> None:
    beat = {
        "purpose": "显示三段",
        "openingHook": "光芒微弱",
        "closingHook": "转身离开",
    }
    block = build_beat_boundary_block(beat, is_first=False)
    assert "光芒微弱" in block
    assert "转身离开" in block
    block_first = build_beat_boundary_block({"purpose": "开场"}, is_first=True)
    assert "首个场景" in block_first


def test_intra_chapter_flags_duplicate_test_result() -> None:
    scenes = [
        {
            "id": "scene-ep01-01",
            "beatId": "beat-ch-ep01-01",
            "body": "他按上魔石碑。斗之气：三段。",
        },
        {
            "id": "scene-ep01-02",
            "beatId": "beat-ch-ep01-02",
            "body": "他又按上石碑，斗之气：三段。",
        },
    ]
    beats = {
        "beat-ch-ep01-01": {"id": "beat-ch-ep01-01", "index": 1, "title": "测验"},
        "beat-ch-ep01-02": {"id": "beat-ch-ep01-02", "index": 2, "title": "三段"},
    }
    issues = check_intra_chapter_continuity(scenes, beats_by_id=beats)
    assert any("重复" in i.get("message", "") for i in issues)


def test_summarize_prior_scene() -> None:
    draft = {"id": "scene-ep01-01", "body": "测验开始" * 20}
    beat = {"id": "b1", "title": "开场", "closingHook": "按上石碑"}
    line = summarize_scene_for_chain(draft, beat)
    assert "scene-ep01-01" in line
    assert "按上石碑" in line


def test_empty_prior_block() -> None:
    assert "第一个场景" in format_prior_scenes_block([])


def test_intra_chapter_duplicate_entry() -> None:
    scenes = [
        {"id": "s1", "beatId": "b1", "body": "萧炎从侧门步入议事厅。"},
        {"id": "s2", "beatId": "b2", "body": "萧炎走进议事厅，众人看他。"},
    ]
    beats = {
        "b1": {"id": "b1", "index": 1},
        "b2": {"id": "b2", "index": 2},
    }
    issues = check_intra_chapter_continuity(scenes, beats_by_id=beats)
    assert any("进厅" in i.get("message", "") or "厅堂" in i.get("message", "") for i in issues)


def test_detect_completed_test_result() -> None:
    events = detect_completed_events(
        ["- scene-01 已发生：斗之气：三段"],
        "他转身离开广场",
    )
    assert any("三段" in e for e in events)
    assert any("离场" in e for e in events)


def test_detect_entry_in_completed_events() -> None:
    events = detect_completed_events(
        ["- s1 萧炎步入议事厅"],
        "他站在厅中央。",
    )
    assert any("议事厅" in e for e in events)


def test_beat1_forbids_result_in_closing() -> None:
    beat = {
        "index": 1,
        "purpose": "测验开始",
        "closingHook": "萧炎深吸一口气，将手掌按上石碑。",
    }
    block = build_beat_boundary_block(beat, is_first=True)
    assert "禁止" in block
    assert "段位数字" in block
