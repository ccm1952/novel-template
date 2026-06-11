# 该文件由 Cursor 自动生成
"""HITL 自动接受策略（autoAcceptPolicy）。

AI 自检通过后，按 project.json.hitl 配置决定是否跳过人工审稿直接进入 CONFIRMED。
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config import ProjectConfig
from ..events import append_event
from . import _chapter_state as cs
from .review import _emit_arc_events_if_ending


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def resolve_auto_accept_mode(project: ProjectConfig, chapter: dict[str, Any]) -> str:
    """解析本章有效的 auto-accept mode。"""
    hitl = project.raw.get("hitl") or {}
    if not hitl.get("enabled", True):
        return "when_gate_pass"

    policy = hitl.get("autoAcceptPolicy") or {}
    mode = policy.get("mode", "never")

    # 兼容旧字段
    if hitl.get("autoAcceptIfNoIssue") and not hitl.get("autoAcceptPolicy"):
        mode = "when_gate_pass"

    longform = policy.get("longformDefaults") or {}
    if longform.get("enabled", True):
        cats = longform.get("modeWhenLengthCategoryIn") or ["novella", "novel"]
        if project.length_category in cats:
            mode = longform.get("defaultMode", mode)

    ch_index = int(chapter.get("index") or 1)
    from_idx = int(policy.get("applyFromChapterIndex", 1))
    to_idx = policy.get("applyToChapterIndex")
    if ch_index < from_idx:
        return "never"
    if to_idx is not None and ch_index > int(to_idx):
        return "never"

    return str(mode)


def evaluate_auto_accept(
    *,
    mode: str,
    gate: dict[str, Any],
    conditions: dict[str, Any] | None = None,
) -> tuple[bool, str]:
    """返回 (是否自动接受, 原因说明)。"""
    cond = conditions or {}
    max_crit = int(cond.get("maxCriticalCount", 0))
    max_must = int(cond.get("maxMustCount", 0))
    min_style = float(cond.get("minStyleOverall", 0.60))
    min_gate = float(cond.get("minGateOverall", 0.70))

    crit = int(gate.get("criticalCount", 0))
    must = int(gate.get("mustCount", 0))
    score = gate.get("score") or {}
    overall = score.get("overall")
    overall_f = float(overall) if isinstance(overall, (int, float)) else None

    if mode == "never":
        return False, "autoAcceptPolicy.mode=never"
    if mode == "always":
        return True, "autoAcceptPolicy.mode=always"
    if mode == "when_gate_pass":
        if gate.get("pass"):
            return True, "GateDecision.pass=true"
        return False, f"GateDecision.pass=false（{gate.get('retryHint', '')}）"
    if mode == "when_no_critical":
        reasons: list[str] = []
        if crit > max_crit:
            reasons.append(f"critical={crit}>{max_crit}")
        if must > max_must:
            reasons.append(f"must={must}>{max_must}")
        if overall_f is not None and overall_f < min_style:
            reasons.append(f"style={overall_f:.2f}<{min_style:.2f}")
        if overall_f is not None and overall_f < min_gate:
            reasons.append(f"overall={overall_f:.2f}<{min_gate:.2f}")
        if reasons:
            return False, "；".join(reasons)
        return True, f"critical≤{max_crit}，must≤{max_must}，满足 when_no_critical"
    return False, f"未知 mode={mode}"


def _write_auto_review_session(
    project: ProjectConfig,
    chapter_id: str,
    *,
    gate: dict[str, Any],
    reason: str,
) -> str:
    """写入最小 review-session，标记自动接受。"""
    short = chapter_id[3:] if chapter_id.startswith("ch-") else chapter_id
    session_id = f"rs-{short}-auto"
    now = _now()
    session = {
        "id": session_id,
        "projectId": project.id,
        "chapterId": chapter_id,
        "state": "CONFIRMED",
        "messages": [{
            "id": f"msg-{uuid.uuid4().hex[:8]}",
            "role": "system",
            "ts": now,
            "content": f"按 autoAcceptPolicy 自动接受。原因：{reason}",
        }],
        "revisionBriefs": [],
        "draftVersions": [],
        "finalConfirmedBy": "auto",
        "discussionRoundCount": 0,
        "maxDiscussionRounds": 10,
        "createdAt": now,
        "updatedAt": now,
        "notes": f"auto-accept; gate.pass={gate.get('pass')}",
    }
    reviews_dir = project.project_root / "reviews" / chapter_id
    reviews_dir.mkdir(parents=True, exist_ok=True)
    (reviews_dir / f"{session_id}.json").write_text(
        json.dumps(session, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return session_id


def confirm_chapter_from_policy(
    *,
    project: ProjectConfig,
    chapter_id: str,
    gate: dict[str, Any],
    reason: str,
) -> dict[str, Any]:
    """自动接受：CONFIRMED + chapter_confirmed 事件（与 review accept 对齐）。"""
    chapter_obj = cs.get_chapter(project.project_root, chapter_id) or {}
    session_id = _write_auto_review_session(
        project, chapter_id, gate=gate, reason=reason,
    )

    cs.set_status(
        project.project_root, chapter_id, "CONFIRMED",
        review_session_id=session_id,
    )

    outline_node_ids = chapter_obj.get("outlineNodeIds") or []
    participant_ids = chapter_obj.get("participantIds") or []
    consequences: list[dict[str, Any]] = [
        {"op": "add", "path": "completedChapterIds", "value": chapter_id},
    ]
    for nid in outline_node_ids:
        consequences.append(
            {"op": "add", "path": "completedOutlineNodeIds", "value": nid},
        )

    append_event(
        project.project_root,
        kind="chapter_confirmed",
        project_id=project.id,
        summary=f"章节确认：{chapter_id} 自动接受（policy；{reason}）",
        story_time=chapter_obj.get("storyTimeEnd") or "INIT",
        consequences=consequences,
        source_refs={
            "agentId": "hitl-policy",
            "stageId": "ai-validation",
            "chapterId": chapter_id,
            "reviewSessionId": session_id,
            "humanActionKind": "auto_accept",
        },
        participants=participant_ids,
        tags=["chapter_confirmed", chapter_id, "auto-accept"],
    )

    _emit_arc_events_if_ending(
        project=project,
        chapter_id=chapter_id,
        chapter_obj=chapter_obj,
        session_id=session_id,
        author="auto",
    )

    append_event(
        project.project_root,
        kind="bible_revision",
        project_id=project.id,
        summary=f"HITL auto-accept：{chapter_id}（{reason}）",
        story_time=chapter_obj.get("storyTimeStart") or "INIT",
        source_refs={
            "agentId": "hitl-policy",
            "stageId": "ai-validation",
            "chapterId": chapter_id,
        },
        tags=["review", chapter_id, "auto_accept"],
    )

    return {
        "autoAccepted": True,
        "sessionId": session_id,
        "reason": reason,
        "status": "CONFIRMED",
    }


def try_apply_auto_accept(
    *,
    project: ProjectConfig,
    chapter_id: str,
    gate: dict[str, Any],
) -> dict[str, Any] | None:
    """若策略允许则自动 CONFIRMED；否则返回 None（保持 AI_VALIDATED）。"""
    chapter = cs.get_chapter(project.project_root, chapter_id)
    if chapter is None:
        return None

    hitl = project.raw.get("hitl") or {}
    if not hitl.get("enabled", True):
        return None

    mode = resolve_auto_accept_mode(project, chapter)
    policy = hitl.get("autoAcceptPolicy") or {}
    conditions = policy.get("conditions") or {}
    ok, reason = evaluate_auto_accept(mode=mode, gate=gate, conditions=conditions)
    if not ok:
        return {"autoAccepted": False, "reason": reason, "mode": mode}

    result = confirm_chapter_from_policy(
        project=project, chapter_id=chapter_id, gate=gate, reason=reason,
    )
    result["mode"] = mode
    return result
