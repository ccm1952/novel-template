# 该文件由 Cursor 自动生成
"""写作指令（WritingDirective）收集与格式化。

从 story-brief.constraints.globalWritingDirectives 与 Chapter.writingDirectives
合并为写作 / Beat 规划阶段使用的列表。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _enabled_directives(items: list[Any] | None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        if item.get("enabled") is False:
            continue
        out.append(item)
    return out


def load_global_writing_directives(project_root: Path) -> list[dict[str, Any]]:
    """从 bible/story-brief.json 读取全书级指令。"""
    brief_p = project_root / "bible" / "story-brief.json"
    if not brief_p.exists():
        return []
    try:
        brief = json.loads(brief_p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    constraints = brief.get("constraints") or {}
    return _enabled_directives(constraints.get("globalWritingDirectives"))


def collect_writing_directives(
    *,
    project_root: Path,
    chapter: dict[str, Any] | None,
    scope: str | None = None,
) -> list[dict[str, Any]]:
    """合并全书 + 章节写作指令；可按 scope 过滤（chapter / beat / scene）。"""
    merged: list[dict[str, Any]] = []
    seen: set[str] = set()
    for d in load_global_writing_directives(project_root):
        did = d.get("id")
        if did and did in seen:
            continue
        if did:
            seen.add(str(did))
        merged.append(d)
    if chapter:
        for d in _enabled_directives(chapter.get("writingDirectives")):
            did = d.get("id")
            if did and did in seen:
                continue
            if did:
                seen.add(str(did))
            merged.append(d)
    if scope:
        merged = [d for d in merged if d.get("scope") in (scope, None) or d.get("scope") == scope]
    return merged


def should_inject_writing_directives(project_raw: dict[str, Any]) -> bool:
    rt = project_raw.get("runtime") or {}
    return bool(rt.get("injectWritingDirectives", True))


def format_directives_for_prompt(directives: list[dict[str, Any]]) -> str:
    """格式化为 prompt 段落。"""
    if not directives:
        return "（无额外写作指令）"
    lines: list[str] = []
    for d in directives:
        sev = d.get("severity", "should")
        text = d.get("text", "")
        did = d.get("id", "")
        lines.append(f"- [{sev}] {did}: {text}")
    return "\n".join(lines)


def should_validate_intents_coverage(project_raw: dict[str, Any]) -> bool:
    rt = project_raw.get("runtime") or {}
    return bool(rt.get("validateIntentsCoverage", True))
