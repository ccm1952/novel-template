# 该文件由 Cursor 自动生成
"""Beat 规划 HITL + 章纲注入 流程单测。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from runtime.config import ProjectConfig, load_global_config
from runtime.stages import _chapter_state as cs
from runtime.stages import beat_planning as beat_stage
from runtime.stages import beat_review as beat_review_stage
from runtime.stages import drafting as draft_stage
from runtime.errors import StageError


def _build_project(project_root: Path, template_root: Path) -> ProjectConfig:
    raw = json.loads((project_root / "project.json").read_text(encoding="utf-8"))
    return ProjectConfig(
        id=raw["id"], title=raw["title"], language=raw["language"],
        project_root=project_root, raw=raw,
    )


def _seed(project_root: Path) -> None:
    bible = project_root / "bible"
    chars_dir = bible / "characters"
    chars_dir.mkdir(parents=True, exist_ok=True)
    (bible / "world.json").write_text(json.dumps({
        "id": "world-001", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "places": [{"id": "loc-classroom", "name": "教室"}],
    }, ensure_ascii=False), encoding="utf-8")
    (bible / "style.json").write_text(json.dumps({
        "id": "sp-001", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "dialogueRatio": {"min": 0.2, "target": 0.35, "max": 0.5},
    }, ensure_ascii=False), encoding="utf-8")
    (chars_dir / "ch-001.json").write_text(json.dumps({
        "id": "ch-001", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "name": "林晓",
        "goals": [{"id": "goal-belong", "status": "active", "description": "归属"}],
    }, ensure_ascii=False), encoding="utf-8")
    (bible / "outline.json").write_text(json.dumps({
        "id": "outline-001", "projectId": project_root.name,
        "createdAt": "2026-05-15T10:00:00Z",
        "structure": "three_act",
        "acts": [{"id": "act-1", "index": 1, "name": "一", "goal": "建", "nodeIds": ["node-1"]}],
        "nodes": [{"id": "node-1", "kind": "setup", "summary": "开学"}],
        "ending": {"nodeId": "node-1", "tone": "open"},
    }, ensure_ascii=False), encoding="utf-8")
    (bible / "relationships.json").write_text(json.dumps({"items": []}, ensure_ascii=False), encoding="utf-8")
    (project_root / "chapters").mkdir(parents=True, exist_ok=True)
    (project_root / "chapters" / "chapters.json").write_text(json.dumps([{
        "id": "ch-ep01", "projectId": project_root.name,
        "index": 1, "title": "第一章", "summary": "转学第一天",
        "purpose": "建立孤独感",
        "estimatedWords": 500,
        "storyTimeStart": "2010-09-01T08:00:00",
        "storyTimeEnd": "2010-09-01T18:00:00",
        "participantIds": ["ch-001"],
        "outlineNodeIds": ["node-1"],
        "actId": "act-1", "actPosition": "setup",
        "status": "PLANNED",
        "writingDirectives": [{
            "id": "wd-ch01-mood",
            "severity": "should",
            "scope": "chapter",
            "text": "基调偏静",
        }],
    }], ensure_ascii=False), encoding="utf-8")
    (project_root / "state").mkdir(parents=True, exist_ok=True)
    (project_root / "state" / "current.json").write_text(json.dumps({
        "projectId": project_root.name,
        "storyTime": "INIT",
        "builtAt": "2026-05-15T10:00:00Z",
        "fromEventOffset": 0,
        "characters": {}, "relationships": {}, "world": {},
    }, ensure_ascii=False), encoding="utf-8")


def _beats_mock(chapter_id: str = "ch-ep01"):
    return {"beats": [{
        "id": f"beat-{chapter_id}-01",
        "projectId": "test",
        "chapterId": chapter_id,
        "index": 1,
        "purpose": "走进教室",
        "storyTime": "2010-09-01T08:00:00",
        "location": "loc-classroom",
        "participantIds": ["ch-001"],
        "expectedWords": 500,
    }]}


def test_beats_then_review_then_draft(
    temp_project_root: Path, template_root: Path, mock_responses, mock_llm,
) -> None:
    cfg = load_global_config(template_root=template_root)
    _seed(temp_project_root)
    project = _build_project(temp_project_root, template_root)

    mock_responses.set("beat-planner", _beats_mock())
    beat_stage.run(project=project, global_config=cfg, llm=mock_llm, chapter_id="ch-ep01")
    ch = cs.get_chapter(project.project_root, "ch-ep01")
    assert ch["status"] == "BEATS_AWAITING_HUMAN"
    assert ch.get("beatPlanVersion") == 1
    assert (project.project_root / "drafts" / "ch-ep01" / "beat-plan-review.json").exists()

    with pytest.raises(StageError, match="BEATS_AWAITING_HUMAN"):
        draft_stage.run(project=project, global_config=cfg, llm=mock_llm, chapter_id="ch-ep01")

    beat_review_stage.run_accept(
        project=project, global_config=cfg, chapter_id="ch-ep01",
    )
    ch = cs.get_chapter(project.project_root, "ch-ep01")
    assert ch["status"] == "BEATS_READY"
    assert ch.get("beatPlanConfirmedBy") == "human"

    mock_responses.set("scene-writer", {
        "id": "scene-ep01-01", "projectId": project.id,
        "chapterId": "ch-ep01", "beatId": "beat-ch-ep01-01",
        "draftVersion": 1, "status": "DRAFT",
        "location": "loc-classroom", "participants": ["ch-001"],
        "body": "林晓走进教室。",
        "wordCount": 8,
        "intents": [{
            "characterId": "ch-001",
            "actionSummary": "走进教室",
            "drivenByGoalId": "goal-belong",
        }],
        "generatedAt": "2026-05-15T10:00:00Z",
    })
    drafts = draft_stage.run(
        project=project, global_config=cfg, llm=mock_llm, chapter_id="ch-ep01",
    )
    assert len(drafts) == 1
    assert cs.get_chapter(project.project_root, "ch-ep01")["status"] == "DRAFTING_DONE"


def test_request_revision_resets_to_planned(
    temp_project_root: Path, template_root: Path, mock_responses, mock_llm,
) -> None:
    cfg = load_global_config(template_root=template_root)
    _seed(temp_project_root)
    project = _build_project(temp_project_root, template_root)
    mock_responses.set("beat-planner", _beats_mock())
    beat_stage.run(project=project, global_config=cfg, llm=mock_llm, chapter_id="ch-ep01")

    beat_review_stage.run_request_revision(
        project=project, global_config=cfg,
        chapter_id="ch-ep01", notes="beat 太少",
    )
    ch = cs.get_chapter(project.project_root, "ch-ep01")
    assert ch["status"] == "PLANNED"
    assert not (project.project_root / "beats" / "ch-ep01.json").exists()
