# 该文件由 Cursor 自动生成
"""intents 覆盖率校验（check_intents_coverage）。

纯程序化：核对 SceneDraft.intents 与 participants、角色目标、正文对齐情况。
"""
from __future__ import annotations

import uuid
from typing import Any


def _new_issue_id() -> str:
    return f"iss-{uuid.uuid4().hex[:12]}"


def _active_goal_ids(character: dict[str, Any]) -> set[str]:
    goals = character.get("goals") or []
    if not goals and isinstance(character.get("core"), dict):
        goals = character["core"].get("goals") or []
    ids: set[str] = set()
    for g in goals:
        if not isinstance(g, dict):
            continue
        gid = g.get("id")
        status = (g.get("status") or "active").lower()
        if gid and status in ("active", "in_progress", ""):
            ids.add(str(gid))
    return ids


def _char_by_id(characters: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {c["id"]: c for c in characters if isinstance(c, dict) and c.get("id")}


def check_intents_coverage(
    scene_draft: dict[str, Any],
    *,
    characters: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """返回 Issue 列表（空 = 通过）。"""
    scene_id = scene_draft.get("id", "scene-unknown")
    participants = list(scene_draft.get("participants") or [])
    intents = scene_draft.get("intents")
    body = scene_draft.get("body") or ""
    issues: list[dict[str, Any]] = []
    char_map = _char_by_id(characters or [])

    if not isinstance(intents, list):
        issues.append(_issue(
            scene_id, "must",
            "SceneDraft 缺少 intents 数组（每位在场角色应有一项结构化意图）。",
            rule_id="R-INTENTS-COVERAGE-01",
        ))
        return issues

    intent_by_char = {}
    for i, intent in enumerate(intents):
        if not isinstance(intent, dict):
            issues.append(_issue(
                scene_id, "must",
                f"intents[{i}] 不是对象。",
                rule_id="R-INTENTS-COVERAGE-01",
            ))
            continue
        cid = intent.get("characterId")
        if not cid:
            issues.append(_issue(
                scene_id, "must",
                f"intents[{i}] 缺少 characterId。",
                rule_id="R-INTENTS-COVERAGE-01",
            ))
            continue
        intent_by_char[str(cid)] = intent

    participant_set = {str(p) for p in participants}
    intent_set = set(intent_by_char.keys())

    if participant_set and intent_set != participant_set:
        missing = participant_set - intent_set
        extra = intent_set - participant_set
        parts = []
        if missing:
            parts.append(f"缺少意图的角色：{sorted(missing)}")
        if extra:
            parts.append(f"多余意图的角色：{sorted(extra)}")
        issues.append(_issue(
            scene_id, "must",
            "intents 数量 / 角色与 participants 不一致。" + "；".join(parts),
            rule_id="R-INTENTS-COVERAGE-01",
        ))

    for cid in participant_set:
        intent = intent_by_char.get(cid)
        if not intent:
            continue
        action = (intent.get("actionSummary") or "").strip()
        if not action:
            issues.append(_issue(
                scene_id, "must",
                f"角色 {cid} 的 intent 缺少 actionSummary。",
                rule_id="R-INTENTS-COVERAGE-01",
                ref=f"intents:{cid}",
            ))

        char = char_map.get(cid)
        if char:
            active_goals = _active_goal_ids(char)
            goal_id = intent.get("drivenByGoalId")
            if active_goals:
                if not goal_id:
                    issues.append(_issue(
                        scene_id, "should",
                        f"角色 {cid} 有 active goal，但 intent 未填 drivenByGoalId。",
                        rule_id="R-GOAL-01",
                        ref=f"intents:{cid}",
                    ))
                elif str(goal_id) not in active_goals:
                    issues.append(_issue(
                        scene_id, "must",
                        f"角色 {cid} 的 drivenByGoalId={goal_id} 不是其 active goal。",
                        rule_id="R-GOAL-01",
                        ref=f"intents:{cid}",
                    ))

        gist = (intent.get("dialogueGist") or "").strip()
        if len(gist) >= 2 and body:
            # 取 gist 中连续 2+ 字的片段，看是否在正文中出现（宽松对齐）
            probe = gist[: min(8, len(gist))]
            if probe and probe not in body:
                issues.append(_issue(
                    scene_id, "should",
                    f"角色 {cid} 的 dialogueGist 在正文中未找到明显对应（探测片段：「{probe}」）。",
                    rule_id="R-INTENTS-COVERAGE-01",
                    ref=f"intents:{cid}",
                ))

    return issues


def _issue(
    scene_id: str,
    severity: str,
    message: str,
    *,
    rule_id: str,
    ref: str | None = None,
) -> dict[str, Any]:
    return {
        "id": _new_issue_id(),
        "severity": severity,
        "category": "continuity",
        "ruleId": rule_id,
        "message": message,
        "createdBy": "skill:check_intents_coverage",
        "location": {"type": "scene", "ref": ref or scene_id},
    }
