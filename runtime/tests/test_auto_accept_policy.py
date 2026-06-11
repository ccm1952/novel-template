# 该文件由 Cursor 自动生成
"""autoAcceptPolicy 单测 + 与 ai_validation 集成。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from runtime.config import ProjectConfig, load_global_config
from runtime.stages import _chapter_state as cs
from runtime.stages import ai_validation as ai_stage
from runtime.stages._hitl_policy import evaluate_auto_accept, resolve_auto_accept_mode, try_apply_auto_accept


def _project(root: Path, raw: dict) -> ProjectConfig:
    (root / "project.json").write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    return ProjectConfig(
        id=raw["id"], title=raw.get("title", "t"),
        language=raw.get("language", "zh-CN"),
        project_root=root, raw=raw,
    )


def test_evaluate_when_no_critical():
    gate = {"pass": False, "criticalCount": 0, "mustCount": 1, "score": {"overall": 0.7}}
    ok, _ = evaluate_auto_accept(
        mode="when_no_critical",
        gate=gate,
        conditions={"maxCriticalCount": 0, "maxMustCount": 2, "minStyleOverall": 0.55},
    )
    assert ok is True


def test_evaluate_never():
    gate = {"pass": True, "criticalCount": 0, "mustCount": 0, "score": {"overall": 0.9}}
    ok, _ = evaluate_auto_accept(mode="never", gate=gate)
    assert ok is False


def test_longform_default_mode():
    raw = {
        "id": "001", "lengthCategory": "novel",
        "hitl": {
            "enabled": True,
            "autoAcceptPolicy": {
                "mode": "never",
                "longformDefaults": {"enabled": True, "defaultMode": "when_no_critical"},
            },
        },
    }
    p = ProjectConfig(id="001", title="t", language="zh-CN", project_root=Path("/tmp"), raw=raw)
    mode = resolve_auto_accept_mode(p, {"index": 1})
    assert mode == "when_no_critical"


def test_ai_validation_auto_accept_to_confirmed(
    temp_project_root: Path, template_root: Path, mock_responses, mock_llm,
) -> None:
    """配置 when_gate_pass 时，自检通过应直接 CONFIRMED。"""
    raw = json.loads((temp_project_root / "project.json").read_text(encoding="utf-8"))
    raw.setdefault("hitl", {})["autoAcceptPolicy"] = {"mode": "when_gate_pass"}
    (temp_project_root / "project.json").write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")

    cfg = load_global_config(template_root=template_root)
    project = ProjectConfig(
        id=raw["id"], title=raw["title"], language=raw["language"],
        project_root=temp_project_root, raw=raw,
    )

    _seed_validation_project(temp_project_root, project.id)
    cs.set_status(temp_project_root, "ch-ep01", "DRAFTING_DONE")

    mock_responses.set("continuity-checker", {"issues": []})
    mock_responses.set("style-auditor", {
        "sceneId": "scene-ep01-01", "overall": 0.85,
        "scores": {"dialogueNaturalness": 0.85, "rhetoricFit": 0.85,
                   "characterVoiceFit": 0.85, "pacing": 0.85, "lyricism": 0.8,
                   "rhythm": 0.85, "fluency": 0.9},
        "issues": [],
    })

    gate = ai_stage.run(
        project=project, global_config=cfg, llm=mock_llm,
        chapter_id="ch-ep01", force=True,
    )
    assert gate.get("autoAccept", {}).get("autoAccepted") is True
    ch = cs.get_chapter(temp_project_root, "ch-ep01")
    assert ch["status"] == "CONFIRMED"


def _seed_validation_project(root: Path, project_id: str) -> None:
    drafts = root / "drafts" / "ch-ep01"
    drafts.mkdir(parents=True, exist_ok=True)
    scene = {
        "id": "scene-ep01-01", "projectId": project_id,
        "chapterId": "ch-ep01", "beatId": "beat-ch-ep01-01",
        "draftVersion": 1, "status": "DRAFT",
        "location": "loc-classroom", "participants": ["ch-001"],
        "body": "林晓走进教室，心情紧张。",
        "wordCount": 12,
        "intents": [{"characterId": "ch-001", "actionSummary": "走进教室"}],
        "generatedAt": "2026-05-15T10:00:00Z",
    }
    (drafts / "scene-ep01-01.json").write_text(json.dumps(scene, ensure_ascii=False), encoding="utf-8")
    bible = root / "bible"
    (bible / "style.json").write_text(json.dumps({
        "id": "sp", "projectId": project_id, "createdAt": "2026-05-15T10:00:00Z",
        "dialogueRatio": {"min": 0.2, "target": 0.35, "max": 0.5},
    }, ensure_ascii=False), encoding="utf-8")
    (bible / "characters" / "ch-001.json").parent.mkdir(parents=True, exist_ok=True)
    (bible / "characters" / "ch-001.json").write_text(json.dumps({
        "id": "ch-001", "projectId": project_id, "createdAt": "2026-05-15T10:00:00Z",
        "name": "林晓",
    }, ensure_ascii=False), encoding="utf-8")
    (root / "chapters" / "chapters.json").parent.mkdir(parents=True, exist_ok=True)
    (root / "chapters" / "chapters.json").write_text(json.dumps([{
        "id": "ch-ep01", "projectId": project_id, "index": 1, "title": "第一章",
        "storyTimeStart": "2010-09-01T08:00:00", "storyTimeEnd": "2010-09-01T18:00:00",
        "participantIds": ["ch-001"], "outlineNodeIds": ["node-1"],
        "actId": "act-1", "actPosition": "setup", "status": "DRAFTING_DONE",
    }], ensure_ascii=False), encoding="utf-8")
    (root / "beats" / "ch-ep01.json").parent.mkdir(parents=True, exist_ok=True)
    (root / "beats" / "ch-ep01.json").write_text(json.dumps([{
        "id": "beat-ch-ep01-01", "projectId": project_id, "chapterId": "ch-ep01",
        "index": 1, "purpose": "开场", "storyTime": "2010-09-01T08:00:00",
        "location": "loc-classroom", "participantIds": ["ch-001"], "expectedWords": 300,
    }], ensure_ascii=False), encoding="utf-8")
    (root / "state").mkdir(parents=True, exist_ok=True)
    (root / "state" / "current.json").write_text(json.dumps({
        "projectId": project_id, "storyTime": "INIT", "builtAt": "2026-05-15T10:00:00Z",
        "fromEventOffset": 0, "characters": {}, "relationships": {}, "world": {},
    }, ensure_ascii=False), encoding="utf-8")
