# 该文件由 Cursor 自动生成
"""作者驱动章表：validate-chapters / split --author-only / import-brief。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from runtime.config import ProjectConfig, load_global_config
from runtime.errors import StageError
from runtime.stages.chapter_validate import run_validate
from runtime.stages.chapter_split import run as run_split
from runtime.stages.import_brief import run as run_import


def _project(root: Path, template_root: Path, **extra_raw) -> tuple:
    raw = json.loads((root / "project.json").read_text(encoding="utf-8"))
    raw.update(extra_raw)
    (root / "project.json").write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    cfg = load_global_config(template_root=template_root)
    proj = ProjectConfig(
        id=raw["id"], title=raw["title"], language=raw["language"],
        project_root=root, raw=raw,
    )
    return cfg, proj


def _minimal_chapter(project_id: str, index: int = 1) -> dict:
    return {
        "id": f"ch-ep{index:02d}",
        "projectId": project_id,
        "index": index,
        "title": f"第{index}章",
        "summary": "测试章梗概",
        "storyTimeStart": f"2024-01-{index:02d}T08:00:00",
        "storyTimeEnd": f"2024-01-{index:02d}T22:00:00",
        "participantIds": ["ch-001"],
        "outlineNodeIds": ["node-1"],
        "actId": "act-1",
        "actPosition": "setup",
        "estimatedWords": 2500,
        "status": "PLANNED",
    }


def test_validate_chapters_passes(temp_project_root: Path, template_root: Path) -> None:
    cfg, project = _project(
        temp_project_root, template_root,
        lengthCategory="short", targetWords=7500,
    )
    chapters = [_minimal_chapter(project.id, i) for i in range(1, 4)]
    (temp_project_root / "chapters").mkdir(parents=True, exist_ok=True)
    (temp_project_root / "chapters" / "chapters.json").write_text(
        json.dumps(chapters, ensure_ascii=False), encoding="utf-8",
    )
    (temp_project_root / "bible" / "story-brief.json").parent.mkdir(parents=True, exist_ok=True)
    (temp_project_root / "bible" / "story-brief.json").write_text(json.dumps({
        "id": "b", "projectId": project.id, "createdAt": "2026-05-15T10:00:00Z",
        "genre": "测试", "lengthCategory": "short", "language": "zh-CN",
        "premise": "测试", "targetWords": 7500,
        "constraints": {"minChapters": 3, "maxChapters": 6},
    }, ensure_ascii=False), encoding="utf-8")
    (temp_project_root / "bible" / "outline.json").write_text(json.dumps({
        "id": "o", "projectId": project.id, "createdAt": "2026-05-15T10:00:00Z",
        "structure": "three_act",
        "acts": [{"id": "act-1", "index": 1, "name": "一", "goal": "g", "nodeIds": ["node-1"]}],
        "nodes": [{"id": "node-1", "kind": "setup", "summary": "s", "isKeyNode": True}],
        "ending": {"nodeId": "node-1", "tone": "open"},
    }, ensure_ascii=False), encoding="utf-8")

    report = run_validate(project=project, schemas_dir=cfg.schemas_dir)
    assert report["chapterCount"] == 3
    assert report["pass"] is True


def test_validate_chapters_word_budget_fails(temp_project_root: Path, template_root: Path) -> None:
    cfg, project = _project(temp_project_root, template_root, targetWords=100000)
    ch = _minimal_chapter(project.id)
    ch["estimatedWords"] = 1000
    (temp_project_root / "chapters" / "chapters.json").write_text(
        json.dumps([ch], ensure_ascii=False), encoding="utf-8",
    )
    with pytest.raises(StageError, match="偏差"):
        run_validate(project=project, schemas_dir=cfg.schemas_dir)


def test_split_author_only(temp_project_root: Path, template_root: Path, mock_llm) -> None:
    cfg, project = _project(
        temp_project_root, template_root,
        runtime={"authoringMode": "author_driven"},
    )
    chapters = [_minimal_chapter(project.id, i) for i in range(1, 4)]
    (temp_project_root / "chapters" / "chapters.json").write_text(
        json.dumps(chapters, ensure_ascii=False), encoding="utf-8",
    )
    (temp_project_root / "bible").mkdir(parents=True, exist_ok=True)
    (temp_project_root / "bible" / "story-brief.json").write_text(json.dumps({
        "id": "b", "projectId": project.id, "createdAt": "2026-05-15T10:00:00Z",
        "genre": "测试", "lengthCategory": "short", "language": "zh-CN",
        "premise": "测试", "targetWords": 7500,
        "constraints": {"minChapters": 3, "maxChapters": 6},
    }, ensure_ascii=False), encoding="utf-8")
    (temp_project_root / "bible" / "outline.json").write_text(json.dumps({
        "id": "o", "projectId": project.id, "createdAt": "2026-05-15T10:00:00Z",
        "structure": "three_act",
        "acts": [{"id": "act-1", "index": 1, "name": "一", "goal": "g", "nodeIds": ["node-1"]}],
        "nodes": [{"id": "node-1", "kind": "setup", "summary": "s"}],
        "ending": {"nodeId": "node-1", "tone": "open"},
    }, ensure_ascii=False), encoding="utf-8")

    out = run_split(
        project=project, global_config=cfg, llm=mock_llm, author_only=True,
    )
    assert len(out) == 3
