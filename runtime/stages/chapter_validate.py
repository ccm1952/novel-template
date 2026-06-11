# 该文件由 Cursor 自动生成
"""作者驱动章表校验（author_driven）。

校验已有 chapters/chapters.json：schema、章数、时间单调、字数和、大纲节点覆盖。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..config import ProjectConfig
from ..errors import StageError
from ..validators import validate_against

LENGTH_CHAPTER_BOUNDS: dict[str, tuple[int, int]] = {
    "flash": (1, 2),
    "short": (3, 6),
    "novella": (7, 25),
    "novel": (25, 80),
}


def _read_json(path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _story_time_key(t: str) -> str:
    return (t or "").strip()


def run_validate(
    *,
    project: ProjectConfig,
    schemas_dir: Path,
    strict_word_budget: bool = True,
    word_tolerance: float = 0.4,
) -> dict[str, Any]:
    """校验 chapters/chapters.json，返回报告 dict；有问题则 raise StageError。"""
    chapters_p = project.project_root / "chapters" / "chapters.json"
    if not chapters_p.exists():
        raise StageError(
            f"缺少 {chapters_p.relative_to(project.project_root)}。"
            "作者驱动模式下请手写章表或运行 novel-cli import-brief。"
        )

    chapters = _read_json(chapters_p)
    if not isinstance(chapters, list) or not chapters:
        raise StageError("chapters/chapters.json 必须为非空数组。")

    issues: list[str] = []
    schemas_dir = schemas_dir  # Path

    for i, ch in enumerate(chapters):
        if not isinstance(ch, dict):
            issues.append(f"chapters[{i}] 不是对象")
            continue
        for err in validate_against(ch, "Chapter", schemas_dir):
            issues.append(f"{ch.get('id', f'chapters[{i}]')}: {err}")

    # 章数区间
    brief_p = project.project_root / "bible" / "story-brief.json"
    brief = _read_json(brief_p) if brief_p.exists() else {}
    constraints = brief.get("constraints") or {}
    cat = project.length_category or brief.get("lengthCategory") or "short"
    default_min, default_max = LENGTH_CHAPTER_BOUNDS.get(cat, (3, 6))
    min_ch = int(constraints.get("minChapters", default_min))
    max_ch = int(constraints.get("maxChapters", default_max))
    n = len(chapters)
    if n < min_ch or n > max_ch:
        issues.append(f"章节数 {n} 不在 [{min_ch}, {max_ch}]（lengthCategory={cat}）")

    # index 连续、时间单调不重叠
    ordered = sorted(chapters, key=lambda c: int(c.get("index") or 0))
    prev_end = ""
    for ch in ordered:
        idx = int(ch.get("index") or 0)
        start = _story_time_key(ch.get("storyTimeStart", ""))
        end = _story_time_key(ch.get("storyTimeEnd", ""))
        if start and end and start > end:
            issues.append(f"{ch.get('id')}: storyTimeStart > storyTimeEnd")
        if prev_end and start and start < prev_end:
            issues.append(f"{ch.get('id')}: storyTime 与上一章重叠（{start} < {prev_end}）")
        if end:
            prev_end = end

    # 字数和
    total_words = sum(int(c.get("estimatedWords") or 0) for c in chapters)
    target = int(
        project.raw.get("targetWords")
        or brief.get("targetWords")
        or 0
    )
    if strict_word_budget and target > 0:
        diff = abs(total_words - target) / target
        if diff > word_tolerance:
            issues.append(
                f"章 estimatedWords 合计 {total_words}，targetWords={target}，"
                f"偏差 {diff:.0%} > 容忍 {word_tolerance:.0%}"
            )

    # 大纲 keyNode 覆盖
    outline_p = project.project_root / "bible" / "outline.json"
    if outline_p.exists():
        outline = _read_json(outline_p)
        key_nodes = [
            n["id"] for n in outline.get("nodes", [])
            if isinstance(n, dict) and n.get("isKeyNode") and n.get("id")
        ]
        covered: set[str] = set()
        for ch in chapters:
            for nid in ch.get("outlineNodeIds") or []:
                covered.add(str(nid))
        missing = [nid for nid in key_nodes if nid not in covered]
        if missing:
            issues.append(f"未覆盖 isKeyNode：{missing[:8]}{'…' if len(missing) > 8 else ''}")

    if issues:
        raise StageError(
            "章表校验未通过（" + str(len(issues)) + " 项）：\n- " + "\n- ".join(issues[:20])
        )

    return {
        "chapterCount": n,
        "totalEstimatedWords": total_words,
        "targetWords": target,
        "lengthCategory": cat,
        "bounds": [min_ch, max_ch],
        "pass": True,
    }
