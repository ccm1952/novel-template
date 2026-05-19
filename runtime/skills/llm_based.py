# 该文件由 Cursor 自动生成
"""LLM 驱动的 skill：detect_continuity_issues / score_text_style。

封装 ContinuityCheckerAgent 与 StyleAuditorAgent 的调用，
对外仅返回结构化结果，便于 ai_validation stage 聚合。
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any

from ..agents._base import AgentContext
from ..agents.continuity_checker import ContinuityCheckerAgent
from ..agents.style_auditor import StyleAuditorAgent


def detect_continuity_issues(
    base_ctx: AgentContext,
    *,
    scene_draft: dict[str, Any],
    world_snapshot: dict[str, Any],
    characters: list[dict[str, Any]],
    relationships: list[dict[str, Any]],
    events_recent: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """对单个 scene 跑事实/时间/在场/关系等一致性检查，返回 issues[]。"""
    ctx = replace(
        base_ctx,
        extra={
            **base_ctx.extra,
            "mode": "scene",
            "sceneDraft": scene_draft,
            "worldSnapshot": world_snapshot,
            "characters": characters,
            "relationships": relationships,
            "eventsRecent": events_recent,
        },
    )
    agent = ContinuityCheckerAgent(ctx)
    result = agent.run()
    issues = (result.payload or {}).get("issues") or []
    for iss in issues:
        loc = iss.get("location") or {}
        if not loc.get("ref"):
            loc["type"] = "scene"
            loc["ref"] = scene_draft.get("id", "?")
            iss["location"] = loc
    return issues


def score_text_style(
    base_ctx: AgentContext,
    *,
    scene_draft: dict[str, Any],
    style_profile: dict[str, Any],
) -> dict[str, Any]:
    """对单个 scene 跑风格审校，返回 { overall, dimensions, issues, positiveNotes }。"""
    text = scene_draft.get("body") or ""
    ctx = replace(
        base_ctx,
        extra={
            **base_ctx.extra,
            "mode": "scene",
            "text": text,
            "styleProfile": style_profile,
            # 把 scene_draft 也注入 ctx：StyleAuditorAgent.post_process 会用 sceneDraft.id 兜底归一化 ref
            "sceneDraft": scene_draft,
        },
    )
    agent = StyleAuditorAgent(ctx)
    result = agent.run()
    payload = result.payload or {}
    issues = payload.get("issues") or []
    for iss in issues:
        loc = iss.get("location") or {}
        if not loc.get("ref"):
            loc["type"] = "scene"
            loc["ref"] = scene_draft.get("id", "?")
            iss["location"] = loc
    payload["issues"] = issues
    return payload
