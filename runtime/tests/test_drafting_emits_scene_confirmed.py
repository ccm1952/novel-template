# 该文件由 Cursor 自动生成
"""Phase 4 · A 路径 3.3 — drafting 发 scene_confirmed 的单元测试。

phase2_smoke 已覆盖「跑完整 drafting 后会发 scene_confirmed + emotion 物化」的主链路。
本文件聚焦更细的边界场景：
  1) 关系 delta：LLM 给 relationshipDeltas，drafting 应该转 relation_update consequence。
  2) 静默过滤：LLM 写了不在 beat.participantIds 的 characterId、不在 relevantRelationships
     的 relationshipId，drafting 应该静默丢掉，不报错也不写脏数据。
  3) 空 / 缺失 exitState：scene_confirmed 仍然要发，只是 consequences=[]。
  4) helper 单独可测：_build_consequences_from_exit_state 行为契约。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from runtime.config import ProjectConfig, load_global_config
from runtime.stages import drafting as draft_stage
from runtime.stages.drafting import _build_consequences_from_exit_state


def _build_project(project_root: Path) -> ProjectConfig:
    raw = json.loads((project_root / "project.json").read_text(encoding="utf-8"))
    return ProjectConfig(
        id=raw["id"], title=raw["title"], language=raw["language"],
        project_root=project_root, raw=raw,
    )


def _seed_minimal_for_drafting(project_root: Path, *, with_relationships: bool = True) -> None:
    """种 drafting 跑所需的最小 bible / chapters / beats。"""
    bible = project_root / "bible"
    chapters_dir = project_root / "chapters"
    beats_dir = project_root / "beats"
    for d in (bible / "characters", chapters_dir, beats_dir):
        d.mkdir(parents=True, exist_ok=True)

    (bible / "world.json").write_text(json.dumps({
        "id": "world-001", "projectId": project_root.name,
        "name": "测试世界",
        "createdAt": "2026-05-15T10:00:00Z",
        "places": [{"id": "loc-classroom", "name": "教室"}],
    }, ensure_ascii=False), encoding="utf-8")
    (bible / "style.json").write_text(json.dumps({
        "id": "style-001", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "tone": "calm", "pov": "third",
    }, ensure_ascii=False), encoding="utf-8")

    for cid in ("ch-001", "ch-002"):
        (bible / "characters" / f"{cid}.json").write_text(json.dumps({
            "id": cid, "projectId": project_root.name,
            "name": f"角色{cid[-3:]}",
            "createdAt": "2026-05-15T10:00:00Z",
            "core": {"roleInStory": "protagonist" if cid == "ch-001" else "deuteragonist"},
            "modules": {},
        }, ensure_ascii=False), encoding="utf-8")

    if with_relationships:
        (bible / "relationships.json").write_text(json.dumps([
            {"id": "rel-001-002", "from": "ch-001", "to": "ch-002",
             "label": "friend",
             "metrics": {"trust": 0.5, "affection": 0.3, "respect": 0.4,
                         "dependency": 0.0, "rivalry": 0.0, "intimacy": 0.2},
             "createdAt": "2026-05-15T10:00:00Z"},
        ], ensure_ascii=False), encoding="utf-8")


    (project_root / "chapters" / "chapters.json").write_text(json.dumps([{
        "id": "ch-ep01", "projectId": project_root.name,
        "index": 1, "title": "测试章", "status": "BEATS_READY",
        "summary": "test", "actPosition": "rising_action",
        "participantIds": ["ch-001", "ch-002"],
    }], ensure_ascii=False), encoding="utf-8")

    (project_root / "beats" / "ch-ep01.json").write_text(json.dumps([{
        "id": "beat-ch-ep01-01",
        "projectId": project_root.name,
        "chapterId": "ch-ep01",
        "index": 1,
        "title": "开场",
        "purpose": "建立场景气氛",
        "storyTime": "2024-03-01T10:00:00",
        "location": "loc-classroom",
        "participantIds": ["ch-001", "ch-002"],
        "expectedWords": 300,
        "tensionLevel": 3,
    }], ensure_ascii=False), encoding="utf-8")


def _seed_envelope_relationships(project_root: Path) -> None:
    """覆盖 relationships.json 为 preparation 真跑产出的 {"items": [...]} 格式。"""
    (project_root / "bible" / "relationships.json").write_text(json.dumps({
        "items": [
            {"id": "rel-001-002", "from": "ch-001", "to": "ch-002",
             "label": "friend",
             "metrics": {"trust": 0.5, "affection": 0.3, "respect": 0.4,
                         "dependency": 0.0, "rivalry": 0.0, "intimacy": 0.2},
             "createdAt": "2026-05-15T10:00:00Z"},
        ],
    }, ensure_ascii=False), encoding="utf-8")


def _scene_payload(exit_state: dict | None) -> dict:
    """构造合规 SceneDraft（只放 drafting 需要的最小字段）。"""
    payload = {
        "id": "scene-ep01-01",
        "projectId": "test",
        "chapterId": "ch-ep01",
        "beatId": "beat-ch-ep01-01",
        "draftVersion": 1,
        "status": "DRAFT",
        "storyTime": "2024-03-01T10:00:00",
        "location": "loc-classroom",
        "participants": ["ch-001", "ch-002"],
        "body": "教室里。" * 60,
        "wordCount": 240,
        "generatedBy": {"agentId": "scene-writer", "tier": "medium"},
        "generatedAt": "2026-05-15T10:00:00Z",
    }
    if exit_state is not None:
        payload["exitState"] = exit_state
    return payload


def _read_scene_confirmed_events(project_root: Path) -> list[dict]:
    path = project_root / "state" / "events.jsonl"
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        ev = json.loads(line)
        if ev.get("kind") == "scene_confirmed":
            out.append(ev)
    return out


# ─────────────────────────────────────────────────────────────


def test_drafting_emits_scene_confirmed_with_relationship_delta(
    temp_project_root, template_root, mock_responses, mock_llm,
):
    """LLM 输出 relationshipDeltas → drafting 转 relation_update consequence。"""
    _seed_minimal_for_drafting(temp_project_root)
    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)

    mock_responses.set("scene-writer", _scene_payload({
        "characterEmotions": [
            {"characterId": "ch-001", "mood": "好奇", "stress": 0.3},
            {"characterId": "ch-002", "mood": "警惕", "stress": 0.5,
             "note": "第一次见面"},
        ],
        "relationshipDeltas": [
            {"relationshipId": "rel-001-002", "trust": 0.1, "affection": 0.05,
             "note": "首次接触建立基础"},
        ],
    }))

    drafts = draft_stage.run(
        project=project, global_config=cfg, llm=mock_llm, chapter_id="ch-ep01",
    )
    assert len(drafts) == 1

    sc_events = _read_scene_confirmed_events(temp_project_root)
    assert len(sc_events) == 1
    sc = sc_events[0]

    cons = sc.get("consequences") or []
    # 2 条 emotion merge（ch-001 + ch-002）+ 1 条 relation_update
    merges = [c for c in cons if c.get("op") == "merge"]
    rel_updates = [c for c in cons if c.get("op") == "relation_update"]
    assert len(merges) == 2, f"emotion merge 数量异常：{merges}"
    assert len(rel_updates) == 1
    rel = rel_updates[0]
    assert rel["path"] == "relationships/rel-001-002"
    assert rel["value"] == {"trust": 0.1, "affection": 0.05}
    assert rel["note"] == "首次接触建立基础"
    # note 在 emotion 里也保留
    ch002_merge = next(c for c in merges if c["path"].startswith("characters/ch-002"))
    assert ch002_merge["note"] == "第一次见面"


def test_drafting_filters_invalid_ids_silently(
    temp_project_root, template_root, mock_responses, mock_llm,
):
    """LLM 写错 characterId / relationshipId，drafting 静默过滤不报错。"""
    _seed_minimal_for_drafting(temp_project_root)
    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)

    mock_responses.set("scene-writer", _scene_payload({
        "characterEmotions": [
            {"characterId": "ch-001", "mood": "好奇"},
            {"characterId": "ch-999-ghost", "mood": "诡异"},  # 不在 beat.participantIds
        ],
        "relationshipDeltas": [
            {"relationshipId": "rel-001-002", "trust": 0.1},  # 合法
            {"relationshipId": "rel-ghost-999", "trust": 0.5},  # 不在 relevantRelationships
        ],
    }))

    drafts = draft_stage.run(
        project=project, global_config=cfg, llm=mock_llm, chapter_id="ch-ep01",
    )
    assert len(drafts) == 1, "非法 id 不应让 drafting 失败"

    sc = _read_scene_confirmed_events(temp_project_root)[0]
    cons = sc.get("consequences") or []
    # 只剩 ch-001 emotion + rel-001-002 update
    paths = [c.get("path") for c in cons]
    assert "characters/ch-001/core/emotionalState" in paths
    assert "characters/ch-999-ghost/core/emotionalState" not in paths
    assert "relationships/rel-001-002" in paths
    assert "relationships/rel-ghost-999" not in paths


def test_drafting_scene_confirmed_no_exit_state_means_empty_consequences(
    temp_project_root, template_root, mock_responses, mock_llm,
):
    """LLM 不出 exitState（旧风格） → scene_confirmed 仍发，consequences=[]。"""
    _seed_minimal_for_drafting(temp_project_root)
    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)

    mock_responses.set("scene-writer", _scene_payload(exit_state=None))

    drafts = draft_stage.run(
        project=project, global_config=cfg, llm=mock_llm, chapter_id="ch-ep01",
    )
    assert len(drafts) == 1
    sc_events = _read_scene_confirmed_events(temp_project_root)
    assert len(sc_events) == 1
    sc = sc_events[0]
    assert sc.get("consequences") == []
    # source_refs / participants / location 仍必须齐全
    srefs = sc.get("sourceRefs") or {}
    assert srefs.get("chapterId") == "ch-ep01"
    assert srefs.get("sceneId") == "scene-ep01-01"
    assert srefs.get("beatId") == "beat-ch-ep01-01"
    assert srefs.get("draftVersion") == 1
    assert sc.get("location") == "loc-classroom"
    assert sc.get("participants") == ["ch-001", "ch-002"]


def test_drafting_accepts_envelope_relationships_format(
    temp_project_root, template_root, mock_responses, mock_llm,
):
    """relationships.json 是 preparation 真跑产出的 {"items": [...]} envelope 格式时，
    drafting 也应该正确解包，不能崩（003 端到端实测踩到的 bug）。"""
    _seed_minimal_for_drafting(temp_project_root)
    _seed_envelope_relationships(temp_project_root)
    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)

    mock_responses.set("scene-writer", _scene_payload({
        "characterEmotions": [{"characterId": "ch-001", "mood": "好奇"}],
        "relationshipDeltas": [{"relationshipId": "rel-001-002", "trust": 0.1}],
    }))

    drafts = draft_stage.run(
        project=project, global_config=cfg, llm=mock_llm, chapter_id="ch-ep01",
    )
    assert len(drafts) == 1
    sc = _read_scene_confirmed_events(temp_project_root)[0]
    cons = sc.get("consequences") or []
    assert any(c.get("path") == "relationships/rel-001-002"
               and c.get("op") == "relation_update" for c in cons), (
        f"envelope 格式 relationships 应该正确解包 → relation_update consequence：{cons}"
    )


def test_drafting_no_relationships_file_works(
    temp_project_root, template_root, mock_responses, mock_llm,
):
    """bible/relationships.json 不存在时（早期项目），drafting 不应崩，
    relationshipDeltas 全部被过滤掉。"""
    _seed_minimal_for_drafting(temp_project_root, with_relationships=False)
    project = _build_project(temp_project_root)
    cfg = load_global_config(template_root=template_root)

    mock_responses.set("scene-writer", _scene_payload({
        "characterEmotions": [{"characterId": "ch-001", "mood": "平静"}],
        "relationshipDeltas": [{"relationshipId": "rel-001-002", "trust": 0.1}],
    }))

    drafts = draft_stage.run(
        project=project, global_config=cfg, llm=mock_llm, chapter_id="ch-ep01",
    )
    assert len(drafts) == 1
    sc = _read_scene_confirmed_events(temp_project_root)[0]
    cons = sc.get("consequences") or []
    # 只剩 ch-001 emotion，没有任何 relation_update（关系档案没建过，全被过滤）
    assert any(c.get("op") == "merge" for c in cons)
    assert not any(c.get("op") == "relation_update" for c in cons)


# ─── _build_consequences_from_exit_state 直测 ───────────────────


@pytest.mark.parametrize("exit_state", [None, {}, {"characterEmotions": [], "relationshipDeltas": []}])
def test_helper_empty_exit_state_returns_empty(exit_state):
    assert _build_consequences_from_exit_state(
        exit_state,
        beat_participant_ids={"ch-001"},
        valid_relationship_ids={"rel-001-002"},
    ) == []


def test_helper_zero_delta_filtered():
    """全 0 的 relationship delta 应被丢掉（避免无意义事件）。"""
    out = _build_consequences_from_exit_state(
        {"relationshipDeltas": [
            {"relationshipId": "rel-001-002", "trust": 0, "affection": 0},
        ]},
        beat_participant_ids={"ch-001"},
        valid_relationship_ids={"rel-001-002"},
    )
    assert out == []


def test_helper_emotion_no_fields_filtered():
    """只有 characterId 没有 mood/stress/energy，应被丢掉。"""
    out = _build_consequences_from_exit_state(
        {"characterEmotions": [{"characterId": "ch-001", "note": "只写了 note"}]},
        beat_participant_ids={"ch-001"},
        valid_relationship_ids=set(),
    )
    assert out == []


def test_helper_keeps_note_when_present():
    out = _build_consequences_from_exit_state(
        {
            "characterEmotions": [
                {"characterId": "ch-001", "mood": "怒", "note": "因 XX 而怒"},
                {"characterId": "ch-001", "stress": 0.4},  # 没 note
            ],
        },
        beat_participant_ids={"ch-001"},
        valid_relationship_ids=set(),
    )
    assert len(out) == 2
    assert out[0].get("note") == "因 XX 而怒"
    assert "note" not in out[1]
