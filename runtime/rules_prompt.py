# 该文件由 Cursor 自动生成
"""写作规则 prompt 装配（写前注入）。

合并 story-brief 约束、world 禁忌、writingDirectives，供 BeatPlanner / SceneWriter 使用。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .writing_directives import collect_writing_directives, format_directives_for_prompt


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def should_inject_rules_prompt(project_raw: dict[str, Any]) -> bool:
    rt = project_raw.get("runtime") or {}
    return bool(rt.get("injectRulesPrompt", True))


def should_validate_writing_directives(project_raw: dict[str, Any]) -> bool:
    rt = project_raw.get("runtime") or {}
    return bool(rt.get("validateWritingDirectives", True))


def build_rules_prompt_bundle(
    *,
    project_root: Path,
    project_raw: dict[str, Any],
    chapter: dict[str, Any] | None = None,
) -> str:
    """生成写前须遵守的规则段落（中文）。"""
    lines: list[str] = []

    brief = _read_json(project_root / "bible" / "story-brief.json") or {}
    constraints = brief.get("constraints") or {}
    for item in constraints.get("mustInclude") or []:
        lines.append(f"- [must/全书] 必须包含：{item}")
    for item in constraints.get("mustAvoid") or []:
        lines.append(f"- [must/全书] 必须避免：{item}")
    for item in constraints.get("contentRestrictions") or []:
        lines.append(f"- [must/尺度] {item}")

    world = _read_json(project_root / "bible" / "world.json") or {}
    for item in world.get("tabu") or []:
        lines.append(f"- [must/禁忌] {item}")
    for rule in world.get("specialRules") or []:
        if isinstance(rule, dict):
            lines.append(f"- [must/世界规则] {rule.get('summary') or rule.get('id', '')}")
        elif isinstance(rule, str):
            lines.append(f"- [must/世界规则] {rule}")

    directives = collect_writing_directives(
        project_root=project_root, chapter=chapter, scope="chapter",
    )
    if directives:
        lines.append("\n## 写作指令（writingDirectives）")
        lines.append(format_directives_for_prompt(directives))

    disabled = (project_raw.get("rules") or {}).get("disable") or []
    if disabled:
        lines.append(f"\n（本项目已禁用软规则：{', '.join(disabled[:8])}）")

    if not lines:
        return "（无额外规则约束）"
    return "\n".join(lines)
