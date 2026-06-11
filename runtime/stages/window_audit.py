# 该文件由 Cursor 自动生成
"""长篇 window 模式审计（每 N 章触发）。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..config import GlobalConfig, ProjectConfig
from ..errors import StageError
from ..events import append_event, materialize_current_snapshot
from ..skills import (
    collect_longform_issues,
    is_longform_length,
    run_longform_window_audit,
)
from ..skills.longform_extra import resolve_length_category
from . import _chapter_state as cs


def _load_all_characters(chars_dir: Path) -> list[dict[str, Any]]:
    if not chars_dir.exists():
        return []
    out: list[dict[str, Any]] = []
    for f in sorted(chars_dir.glob("*.json")):
        try:
            out.append(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return out


def _read_events(project_root: Path) -> list[dict[str, Any]]:
    p = project_root / "state" / "events.jsonl"
    if not p.exists():
        return []
    out: list[dict[str, Any]] = []
    for ln in p.read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if ln:
            try:
                out.append(json.loads(ln))
            except json.JSONDecodeError:
                pass
    return out


def run(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    chapter_id: str,
    window_size: int | None = None,
) -> dict[str, Any]:
    """对截至 chapter_id 的最近 N 章跑 window 审计，写入 qa/window-reports/。"""
    length_cat = resolve_length_category(project.project_root, project.raw)
    if not is_longform_length(length_cat):
        return {"skipped": True, "reason": f"lengthCategory={length_cat}"}

    chapter = cs.get_chapter(project.project_root, chapter_id)
    if chapter is None:
        raise StageError(f"找不到章节 {chapter_id}")

    rt = project.runtime_options or {}
    ws = int(window_size or rt.get("longformWindowSize", 5))

    bible = project.project_root / "bible"
    outline = json.loads((bible / "outline.json").read_text(encoding="utf-8"))
    world = json.loads((bible / "world.json").read_text(encoding="utf-8"))
    rels_raw = json.loads((bible / "relationships.json").read_text(encoding="utf-8"))
    relationships = rels_raw if isinstance(rels_raw, list) else (rels_raw.get("items") or [])
    characters = _load_all_characters(bible / "characters")
    chapters = cs.load_chapters(project.project_root)
    events = _read_events(project.project_root)

    pack = run_longform_window_audit(
        project_root=project.project_root,
        chapter_id=chapter_id,
        length_category=length_cat,
        chapters=chapters,
        outline=outline,
        characters=characters,
        events=events,
        world_setting=world,
        relationships=relationships,
        window_size=ws,
    )
    issues = collect_longform_issues(pack)
    crit = sum(1 for i in issues if i.get("severity") == "critical")

    out_dir = project.project_root / "qa" / "window-reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "chapterId": chapter_id,
        "windowSize": ws,
        "criticalCount": crit,
        "issueCount": len(issues),
        "issues": issues[:64],
        "pack": pack,
    }
    out_path = out_dir / f"{chapter_id}.json"
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    append_event(
        project.project_root,
        kind="bible_revision",
        project_id=project.id,
        summary=f"Longform window 审计：{chapter_id}（窗口 {ws} 章，critical={crit}）",
        story_time=chapter.get("storyTimeEnd") or "INIT",
        source_refs={
            "agentId": "longform-continuity-auditor",
            "stageId": "window-audit",
            "chapterId": chapter_id,
            "mode": "window",
        },
        tags=["longform", "window", chapter_id],
    )
    materialize_current_snapshot(project.project_root)

    return {
        "reportPath": str(out_path),
        "criticalCount": crit,
        "issueCount": len(issues),
        "windowSize": ws,
        "pass": crit == 0,
    }


def should_trigger_window_audit(project: ProjectConfig, chapter: dict[str, Any]) -> bool:
    """落盘后是否触发 window 扫描。"""
    length_cat = resolve_length_category(project.project_root, project.raw)
    if not is_longform_length(length_cat):
        return False
    rt = project.runtime_options or {}
    every = int(rt.get("longformAuditTriggerEveryN", 5))
    if every <= 0:
        return False
    idx = int(chapter.get("index") or 0)
    return idx > 0 and idx % every == 0
