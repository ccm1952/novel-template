# 该文件由 Cursor 自动生成
"""Stage 2: Beat Planning（单章）。

输入：chapters/chapters.json + bible/* + state/current.json（如有）
输出：beats/<chapterId>.json（裸数组 Beat[]）
事件：bible_revision（MVP 复用；后续可改为 beat_plan_revision）
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from ..agents import AgentContext
from ..agents.beat_planner import BeatPlannerAgent
from ..config import GlobalConfig, ProjectConfig
from ..errors import StageError
from ..events import append_event, materialize_current_snapshot
from ..llm import LLMClient
from ..rules_prompt import build_rules_prompt_bundle, should_inject_rules_prompt
from ..beat_chain import check_beat_hook_chain
from ..writing_directives import (
    collect_writing_directives,
    format_directives_for_prompt,
    should_inject_writing_directives,
)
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

    writing_directives: list = []
    if should_inject_writing_directives(project.raw):
        writing_directives = collect_writing_directives(
            project_root=project.project_root,
            chapter=chapter,
            scope="chapter",
        )

    ctx = AgentContext(
        project=project, global_config=global_config, llm=llm,
        extra={
            "chapter": chapter,
            "outlineSummary": outline_summary,
            "worldSnapshot": snapshot,
            "relevantCharacters": relevant_chars,
            "relevantRelationships": relevant_rels,
            "writingDirectives": writing_directives,
            "writingDirectivesText": format_directives_for_prompt(writing_directives),
            "rulesPromptText": (
                build_rules_prompt_bundle(
                    project_root=project.project_root,
                    project_raw=project.raw,
                    chapter=chapter,
                )
                if should_inject_rules_prompt(project.raw)
                else "（无）"
            ),
        },
    )
    payload = BeatPlannerAgent(ctx).run().payload
    beats = payload["beats"]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(beats, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # Beat 规划版本 + 审稿记录
    chapters_all = cs.load_chapters(project.project_root)
    beat_plan_version = 1
    for ch in chapters_all:
        if ch.get("id") == chapter_id:
            beat_plan_version = int(ch.get("beatPlanVersion") or 0) + 1
            ch["beatPlanVersion"] = beat_plan_version
            ch.pop("beatPlanConfirmedAt", None)
            ch.pop("beatPlanConfirmedBy", None)
            break
    cs.save_chapters(project.project_root, chapters_all)

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    short = chapter_id[3:] if chapter_id.startswith("ch-") else chapter_id
    review_path = project.project_root / "drafts" / chapter_id / "beat-plan-review.json"
    review_path.parent.mkdir(parents=True, exist_ok=True)
    chain_issues = check_beat_hook_chain(beats)
    review_path.write_text(
        json.dumps({
            "id": f"bpr-{short}",
            "projectId": project.id,
            "chapterId": chapter_id,
            "beatPlanVersion": beat_plan_version,
            "state": "AWAITING_HUMAN",
            "beatsSnapshot": beats,
            "chainIssues": chain_issues,
            "messages": [{
                "id": f"msg-{uuid.uuid4().hex[:8]}",
                "role": "beat-planner",
                "ts": now,
                "content": (
                    f"已规划 {len(beats)} 个 beat，待人工确认。"
                    + (
                        f"（Beat 链警告 {len(chain_issues)} 条，确认前请查看 chainIssues）"
                        if chain_issues else ""
                    )
                ),
            }],
            "createdAt": now,
            "updatedAt": now,
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    append_event(
        project.project_root,
        kind="bible_revision",
        project_id=project.id,
        summary=f"BeatPlan：{chapter_id} 规划 {len(beats)} 个 beat（待确认）",
        story_time=chapter.get("storyTimeStart") or "INIT",
        source_refs={
            "agentId": "beat-planner",
            "stageId": "beat-planning",
            "chapterId": chapter_id,
            "beatPlanVersion": beat_plan_version,
        },
        tags=["beats", chapter_id],
    )

    # 状态推进：PLANNED → BEATS_AWAITING_HUMAN（确认后 → BEATS_READY）
    cs.safe_set_status(project.project_root, chapter_id, "BEATS_AWAITING_HUMAN")

    return beats
