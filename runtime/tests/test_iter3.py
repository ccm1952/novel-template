# 该文件由 Cursor 自动生成
"""迭代 3：规则双通道 / window 审计 / chapter-batch。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from runtime.config import ProjectConfig, load_global_config
from runtime.rules_prompt import build_rules_prompt_bundle
from runtime.skills.writing_directives_check import check_writing_directives
from runtime.stages import _chapter_state as cs
from runtime.stages.window_audit import run as run_window, should_trigger_window_audit
from runtime.skills.longform import run_longform_window_audit, is_longform_length


def test_rules_prompt_includes_tabu(temp_project_root: Path) -> None:
    (temp_project_root / "bible").mkdir(parents=True, exist_ok=True)
    (temp_project_root / "bible" / "world.json").write_text(json.dumps({
        "id": "w", "projectId": "x", "createdAt": "2026-01-01T00:00:00Z",
        "tabu": ["血腥描写"],
    }, ensure_ascii=False), encoding="utf-8")
    raw = json.loads((temp_project_root / "project.json").read_text(encoding="utf-8"))
    text = build_rules_prompt_bundle(
        project_root=temp_project_root, project_raw=raw, chapter=None,
    )
    assert "血腥描写" in text


def test_writing_directives_check_tabu(temp_project_root: Path) -> None:
    (temp_project_root / "bible").mkdir(parents=True, exist_ok=True)
    (temp_project_root / "bible" / "world.json").write_text(json.dumps({
        "id": "w", "projectId": "x", "createdAt": "2026-01-01T00:00:00Z",
        "tabu": ["违禁词XYZ"],
    }, ensure_ascii=False), encoding="utf-8")
    raw = json.loads((temp_project_root / "project.json").read_text(encoding="utf-8"))
    issues = check_writing_directives(
        {"id": "s1", "body": "这里有违禁词XYZ出现。"},
        project_root=temp_project_root,
        project_raw=raw,
    )
    assert any(i.get("severity") == "must" for i in issues)


def test_window_audit_skips_short(temp_project_root: Path, template_root: Path) -> None:
    cfg = load_global_config(template_root=template_root)
    raw = json.loads((temp_project_root / "project.json").read_text(encoding="utf-8"))
    project = ProjectConfig(
        id=raw["id"], title=raw["title"], language=raw["language"],
        project_root=temp_project_root, raw=raw,
    )
    result = run_window(project=project, global_config=cfg, chapter_id="ch-ep01")
    assert result.get("skipped") is True


def test_should_trigger_window_every_n(temp_project_root: Path) -> None:
    raw = json.loads((temp_project_root / "project.json").read_text(encoding="utf-8"))
    raw["lengthCategory"] = "novel"
    raw["runtime"] = {"longformAuditTriggerEveryN": 5}
    project = ProjectConfig(
        id=raw["id"], title=raw["title"], language=raw["language"],
        project_root=temp_project_root, raw=raw,
    )
    assert should_trigger_window_audit(project, {"index": 5}) is True
    assert should_trigger_window_audit(project, {"index": 3}) is False


def test_longform_window_mode_pack() -> None:
    chapters = [
        {"id": f"ch-ep{i:02d}", "index": i, "storyTimeStart": f"2024-01-{i:02d}T08:00:00",
         "storyTimeEnd": f"2024-01-{i:02d}T22:00:00", "participantIds": ["ch-001"],
         "outlineNodeIds": ["n1"]}
        for i in range(1, 8)
    ]
    pack = run_longform_window_audit(
        project_root=Path("."),
        chapter_id="ch-ep07",
        length_category="novel",
        chapters=chapters,
        outline={"subplots": [], "nodes": []},
        characters=[],
        events=[],
        window_size=5,
    )
    assert pack.get("mode") == "window"
    assert pack.get("windowChapterIds") == [f"ch-ep{i:02d}" for i in range(3, 8)]
