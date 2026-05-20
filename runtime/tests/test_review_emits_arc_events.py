# 该文件由 Cursor 自动生成
"""review accept 结局章自动 emit 弧线终态事件的单测（3.4）。

覆盖 _emit_arc_events_if_ending helper 的核心判定：
  1. ending node ∈ chapter.outlineNodeIds  → emit N 条 character_attribute_change
  2. ending node ∉ chapter.outlineNodeIds  → emit 0
  3. outline.json 不存在 / outline.ending 缺失 → emit 0（静默 fallback）
  4. characterEndStates 含不在 participantIds 中的角色 → 跳过该角色

helper 与 backfill-stage 行为对称；同 kind / 同 consequences 结构，便于 backfill
重跑时按「sourceRefs.characterId 触达过 arc kind」幂等跳过。
"""
from __future__ import annotations

import json
from pathlib import Path

from runtime.config import ProjectConfig
from runtime.stages.review import _emit_arc_events_if_ending


def _build_project(project_root: Path) -> ProjectConfig:
    raw = {
        "id": project_root.name,
        "title": "T",
        "language": "zh-CN",
        "schemaVersion": "1.0",
    }
    (project_root / "project.json").write_text(
        json.dumps(raw, ensure_ascii=False), encoding="utf-8"
    )
    return ProjectConfig(
        id=raw["id"], title=raw["title"], language=raw["language"],
        project_root=project_root, raw=raw,
    )


def _seed_outline_with_ending(
    project_root: Path,
    *,
    ending_node_id: str = "node-ending-001",
    character_end_states: list[dict] | None = None,
) -> None:
    bible = project_root / "bible"
    bible.mkdir(parents=True, exist_ok=True)
    outline = {
        "id": "outline-001",
        "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "structureType": "single_act",
        "acts": [],
        "plotPoints": [],
        "ending": {
            "nodeId": ending_node_id,
            "tone": "bittersweet",
            "characterEndStates": character_end_states or [
                {
                    "characterId": "ch-001",
                    "endState": "找到归属感。",
                    "primaryGoalStatus": "achieved",
                    "wealthLevel": 50,
                },
                {
                    "characterId": "ch-002",
                    "endState": "看到学生成长。",
                    "primaryGoalStatus": "achieved",
                },
            ],
        },
    }
    (bible / "outline.json").write_text(
        json.dumps(outline, ensure_ascii=False), encoding="utf-8"
    )
    chars_dir = bible / "characters"
    chars_dir.mkdir(parents=True, exist_ok=True)
    for cid, name in [("ch-001", "林晓"), ("ch-002", "苏韵")]:
        (chars_dir / f"{cid}.json").write_text(
            json.dumps({"id": cid, "name": name}, ensure_ascii=False),
            encoding="utf-8",
        )
    (project_root / "state").mkdir(parents=True, exist_ok=True)


def _read_arc_events(project_root: Path) -> list[dict]:
    events_path = project_root / "state" / "events.jsonl"
    if not events_path.exists():
        return []
    out = []
    for line in events_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        ev = json.loads(line)
        if ev.get("kind") == "character_attribute_change":
            out.append(ev)
    return out


def test_ending_chapter_emits_arc_events(tmp_path: Path) -> None:
    project = _build_project(tmp_path)
    _seed_outline_with_ending(tmp_path)
    chapter_obj = {
        "id": "ch-ep04",
        "outlineNodeIds": ["node-mid-001", "node-ending-001"],
        "participantIds": ["ch-001", "ch-002"],
        "storyTimeEnd": "2010-12-31T23:00:00",
    }
    emitted = _emit_arc_events_if_ending(
        project=project,
        chapter_id="ch-ep04",
        chapter_obj=chapter_obj,
        session_id="rs-test-001",
        author="tester",
    )
    assert emitted == 2, f"应 emit 2 条（ch-001 + ch-002），实际 {emitted}"

    events = _read_arc_events(tmp_path)
    assert len(events) == 2

    ch001_ev = next(e for e in events if (e.get("sourceRefs") or {}).get("characterId") == "ch-001")
    assert ch001_ev["sourceRefs"]["chapterId"] == "ch-ep04"
    assert ch001_ev["sourceRefs"]["reviewSessionId"] == "rs-test-001"
    assert "ch-001" in (ch001_ev.get("participants") or [])
    assert "arc-progress" in (ch001_ev.get("tags") or [])
    assert "ending" in (ch001_ev.get("tags") or [])
    cons = ch001_ev.get("consequences") or []
    assert len(cons) == 1
    assert cons[0]["op"] == "merge"
    assert cons[0]["path"] == "characters/ch-001/finalState"
    assert cons[0]["value"]["endState"] == "找到归属感。"
    assert cons[0]["value"]["primaryGoalStatus"] == "achieved"
    assert cons[0]["value"]["wealthLevel"] == 50
    assert "林晓" in ch001_ev["summary"]

    ch002_ev = next(e for e in events if (e.get("sourceRefs") or {}).get("characterId") == "ch-002")
    ch002_value = ch002_ev["consequences"][0]["value"]
    assert ch002_value["primaryGoalStatus"] == "achieved"
    assert "wealthLevel" not in ch002_value, "ch-002 未给 wealthLevel，consequences 不应写入"


def test_non_ending_chapter_emits_nothing(tmp_path: Path) -> None:
    project = _build_project(tmp_path)
    _seed_outline_with_ending(tmp_path)
    chapter_obj = {
        "id": "ch-ep01",
        "outlineNodeIds": ["node-hook-001"],
        "participantIds": ["ch-001"],
    }
    emitted = _emit_arc_events_if_ending(
        project=project,
        chapter_id="ch-ep01",
        chapter_obj=chapter_obj,
        session_id="rs-test-002",
        author="tester",
    )
    assert emitted == 0
    assert _read_arc_events(tmp_path) == []


def test_no_outline_ending_silently_skips(tmp_path: Path) -> None:
    """outline.json 不存在 / 没有 ending 块 → 静默跳过（回退给 backfill 兜底）。"""
    project = _build_project(tmp_path)
    bible = tmp_path / "bible"
    bible.mkdir(parents=True, exist_ok=True)
    (bible / "outline.json").write_text(json.dumps({
        "id": "outline-001",
        "projectId": project.id,
        "createdAt": "2026-05-15T10:00:00Z",
        "structureType": "single_act",
        "acts": [],
        "plotPoints": [],
    }, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "state").mkdir(parents=True, exist_ok=True)
    chapter_obj = {
        "id": "ch-ep01",
        "outlineNodeIds": ["node-x"],
        "participantIds": ["ch-001"],
    }
    emitted = _emit_arc_events_if_ending(
        project=project,
        chapter_id="ch-ep01",
        chapter_obj=chapter_obj,
        session_id="rs-test-003",
        author="tester",
    )
    assert emitted == 0
    assert _read_arc_events(tmp_path) == []

    project2_root = tmp_path / "p2"
    project2_root.mkdir()
    project2 = _build_project(project2_root)
    emitted2 = _emit_arc_events_if_ending(
        project=project2,
        chapter_id="ch-ep01",
        chapter_obj=chapter_obj,
        session_id="rs-test-003b",
        author="tester",
    )
    assert emitted2 == 0


def test_character_not_in_participants_is_skipped(tmp_path: Path) -> None:
    """characterEndStates 含某角色，但该角色不在结局章 participantIds 中 → 跳过该角色，
    其余角色照常 emit；这部分 missing 角色由 backfill 兜底。"""
    project = _build_project(tmp_path)
    _seed_outline_with_ending(
        tmp_path,
        character_end_states=[
            {"characterId": "ch-001", "endState": "A", "primaryGoalStatus": "achieved"},
            {"characterId": "ch-002", "endState": "B", "primaryGoalStatus": "achieved"},
            {"characterId": "ch-003", "endState": "C", "primaryGoalStatus": "achieved"},
        ],
    )
    chapter_obj = {
        "id": "ch-ep04",
        "outlineNodeIds": ["node-ending-001"],
        "participantIds": ["ch-001", "ch-002"],
    }
    emitted = _emit_arc_events_if_ending(
        project=project,
        chapter_id="ch-ep04",
        chapter_obj=chapter_obj,
        session_id="rs-test-004",
        author="tester",
    )
    assert emitted == 2
    events = _read_arc_events(tmp_path)
    cids = {(e.get("sourceRefs") or {}).get("characterId") for e in events}
    assert cids == {"ch-001", "ch-002"}, f"ch-003 不在 participants 应被跳过，实际：{cids}"
