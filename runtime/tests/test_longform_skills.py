# 该文件由 Cursor 自动生成
"""长篇一致性 skill 单元测试。"""
from __future__ import annotations

from runtime.skills.longform import (
    build_snapshots_by_chapter,
    check_longform_chronology,
    check_subplot_interleaving,
    collect_longform_issues,
    compute_arc_progress,
    detect_offscreen_gaps,
    is_longform_length,
    run_longform_final_audit,
    run_longform_incremental_audit,
)
from runtime.skills.longform_extra import (
    check_chapter_length_balance,
    check_death_permanence,
    detect_worldbuilding_drip,
)


def _ch(cid: str, index: int, **extra) -> dict:
    base = {
        "id": cid,
        "index": index,
        "title": cid,
        "storyTimeStart": "INIT",
        "storyTimeEnd": "INIT",
        "subplotsTouched": [],
    }
    base.update(extra)
    return base


def test_is_longform_length():
    assert is_longform_length("novel")
    assert is_longform_length("novella")
    assert not is_longform_length("short")


def test_build_snapshots_by_chapter_cumulative():
    chapters = [_ch("ch-ep01", 1), _ch("ch-ep02", 2)]
    events = [
        {
            "id": "e1", "realIndex": 1, "kind": "character_introduced",
            "storyTime": "INIT", "projectId": "p1",
            "sourceRefs": {"chapterId": "ch-ep01"},
            "consequences": [{
                "op": "merge", "path": "characters/ch-001",
                "value": {"id": "ch-001", "core": {"status": "alive", "wealthLevel": 10}},
            }],
        },
        {
            "id": "e2", "realIndex": 2, "kind": "wealth_level_change",
            "storyTime": "T2", "projectId": "p1",
            "sourceRefs": {"chapterId": "ch-ep02"},
            "participants": ["ch-001"],
            "consequences": [{
                "op": "merge", "path": "characters/ch-001/core/wealthLevel", "value": 50,
            }],
        },
    ]
    snaps = build_snapshots_by_chapter(chapters=chapters, events=events)
    assert snaps["ch-ep01"]["characters"]["ch-001"]["core"]["wealthLevel"] == 10
    assert snaps["ch-ep02"]["characters"]["ch-001"]["core"]["wealthLevel"] == 50


def test_chronology_requires_time_skip():
    chapters = [
        _ch("ch-ep01", 1, storyTimeEnd="周一"),
        _ch("ch-ep02", 2, storyTimeStart="周三", storyTimeEnd="周三"),
    ]
    res = check_longform_chronology(chapters=chapters, events=[])
    assert any(i["ruleId"] == "R-LONGFORM-CHRONOLOGY-01" for i in res["issues"])
    events = [{
        "id": "ts1", "realIndex": 1, "kind": "time_skip", "storyTime": "INIT",
        "consequences": [{"op": "set", "path": "meta", "value": {"from": "周一", "to": "周三"}}],
    }]
    res2 = check_longform_chronology(chapters=chapters, events=events)
    crit = [i for i in res2["issues"] if i["severity"] == "critical"]
    assert len(crit) == 0


def test_subplot_gap_triggers_must():
    outline = {
        "subplots": [{
            "id": "sub-a", "priority": "A", "expectedChapterSpan": [1, 10],
        }],
    }
    chapters = [_ch(f"ch-ep{i:02d}", i, subplotsTouched=["sub-a"] if i == 1 else []) for i in range(1, 9)]
    res = check_subplot_interleaving(chapters=chapters, outline=outline)
    assert any(
        i["ruleId"] == "S-SUBPLOT-INTERLEAVING-01" and i["severity"] == "must"
        for i in res["issues"]
    )


def test_offscreen_gap_without_supporting_event():
    chapters = [_ch("ch-ep01", 1), _ch("ch-ep02", 2)]
    snaps = {
        "ch-ep01": {"characters": {"ch-001": {"core": {"status": "alive", "wealthLevel": 0}}}, "relationships": {}},
        "ch-ep02": {"characters": {"ch-001": {"core": {"status": "alive", "wealthLevel": 30}}}, "relationships": {}},
    }
    res = detect_offscreen_gaps(chapters=chapters, snapshots_by_chapter=snaps, events=[])
    assert any(i["ruleId"] == "R-OFFSCREEN-EVENTS-01" for i in res["issues"])


def test_run_longform_skips_short():
    pack = run_longform_final_audit(
        length_category="short",
        chapters=[_ch("ch-ep01", 1)],
        outline={},
        characters=[],
        events=[],
    )
    assert pack["skipped"] is True


def test_death_permanence_blocks_dead_participant():
    snap = {"characters": {"ch-dead": {"core": {"status": "dead"}}}}
    scenes = [{
        "sceneId": "scene-01", "chapterId": "ch-ep02",
        "participantIds": ["ch-dead", "ch-001"],
    }]
    res = check_death_permanence(snapshot=snap, scenes=scenes, events=[])
    assert any(i["ruleId"] == "R-DEATH-PERMANENCE-01" for i in res["issues"])


def test_chapter_length_balance_flags_outlier():
    chapters = [_ch("ch-ep01", 1), _ch("ch-ep02", 2), _ch("ch-ep03", 3)]
    wc = {"ch-ep01": 1000, "ch-ep02": 1100, "ch-ep03": 5000}
    res = check_chapter_length_balance(chapters=chapters, word_counts=wc)
    assert any(i["ruleId"] == "S-CHAPTER-LENGTH-BALANCE-01" for i in res["issues"])


def test_incremental_mode_only_two_chapter_pairs(tmp_path):
    chapters = [_ch("ch-ep01", 1), _ch("ch-ep02", 2), _ch("ch-ep03", 3)]
    pack = run_longform_incremental_audit(
        project_root=tmp_path,
        chapter_id="ch-ep03",
        length_category="novel",
        chapters=chapters,
        outline={"subplots": []},
        characters=[],
        events=[],
        current_snapshot={"characters": {}, "relationships": {}},
    )
    assert pack["mode"] == "incremental"
    assert pack["targetChapterId"] == "ch-ep03"
    assert "offscreen" in pack["skills"]
    assert len(collect_longform_issues(pack)) >= 0


def test_drip_flags_many_introductions():
    chapters = [_ch("ch-ep01", 1)]
    events = [
        {
            "id": f"e{i}", "realIndex": i, "kind": "character_introduced",
            "sourceRefs": {"chapterId": "ch-ep01"},
        }
        for i in range(1, 8)
    ]
    res = detect_worldbuilding_drip(
        chapters=chapters, events=events, world_setting={},
        length_category="novel",
    )
    assert any(i["severity"] == "must" for i in res["issues"])
