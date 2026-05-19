# 该文件由 Cursor 自动生成
"""Stage 2: Beat Planning（单章）。

输入：chapters/chapters.json + bible/* + state/current.json（如有）
输出：beats/<chapterId>.json（裸数组 Beat[]）
事件：bible_revision（MVP 复用；后续可改为 beat_plan_revision）
"""
from __future__ import annotations

import json
from typing import Any

from ..agents import AgentContext
from ..agents.beat_planner import BeatPlannerAgent
from ..config import GlobalConfig, ProjectConfig
from ..errors import StageError
from ..events import append_event, materialize_current_snapshot
from ..llm import LLMClient
from . import _chapter_state as cs


def run(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    llm: LLMClient,
    chapter_id: str,
    force: bool = False,
) -> list[dict[str, Any]]:
    out_path = project.project_root / "beats" / f"{chapter_id}.json"
    if out_path.exists() and not force:
        raise StageError(
            f"{out_path} 已存在。用 --force 覆盖，或先删除该文件再跑。"
        )

    # 加载上下文
    chapters_p = project.project_root / "chapters" / "chapters.json"
    if not chapters_p.exists():
        raise StageError("chapters/chapters.json 不存在，请先跑 novel-cli split。")
    chapters = json.loads(chapters_p.read_text(encoding="utf-8"))
    chapter = next((c for c in chapters if c.get("id") == chapter_id), None)
    if chapter is None:
        valid = ", ".join(c.get("id", "") for c in chapters)
        raise StageError(f"找不到 chapter {chapter_id}。可用：{valid}")

    bible = project.project_root / "bible"
    outline = json.loads((bible / "outline.json").read_text(encoding="utf-8"))
    rels_all = []
    rels_p = bible / "relationships.json"
    if rels_p.exists():
        rels_all = json.loads(rels_p.read_text(encoding="utf-8")).get("items", [])

    # 只挑本章相关的 character / relationship
    pids = set(chapter.get("participantIds", []))
    chars_dir = bible / "characters"
    relevant_chars = []
    if chars_dir.exists():
        for f in sorted(chars_dir.glob("*.json")):
            c = json.loads(f.read_text(encoding="utf-8"))
            if c.get("id") in pids:
                relevant_chars.append(c)
    relevant_rels = [
        r for r in rels_all
        if r.get("from") in pids and r.get("to") in pids
    ]

    # WorldSnapshot：截至本章开头
    snapshot = materialize_current_snapshot(project.project_root)

    # outline 摘要（裁掉无关字段，省 token）
    outline_summary = {
        "id": outline.get("id"),
        "structure": outline.get("structure"),
        "ending": outline.get("ending"),
        "subplots": outline.get("subplots", []),
        "tensionCurve": outline.get("tensionCurve", []),
        "relevantNodes": [
            n for n in outline.get("nodes", [])
            if n.get("id") in chapter.get("outlineNodeIds", [])
        ],
    }

    ctx = AgentContext(
        project=project, global_config=global_config, llm=llm,
        extra={
            "chapter": chapter,
            "outlineSummary": outline_summary,
            "worldSnapshot": snapshot,
            "relevantCharacters": relevant_chars,
            "relevantRelationships": relevant_rels,
        },
    )
    payload = BeatPlannerAgent(ctx).run().payload
    beats = payload["beats"]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(beats, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    append_event(
        project.project_root,
        kind="bible_revision",
        project_id=project.id,
        summary=f"BeatPlan：{chapter_id} 规划 {len(beats)} 个 beat",
        story_time=chapter.get("storyTimeStart") or "INIT",
        source_refs={
            "agentId": "beat-planner",
            "stageId": "beat-planning",
            "chapterId": chapter_id,
        },
        tags=["beats", chapter_id],
    )

    # 状态推进：PLANNED → BEATS_READY
    cs.safe_set_status(project.project_root, chapter_id, "BEATS_READY")

    return beats
