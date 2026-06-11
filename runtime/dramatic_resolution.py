# 该文件由 Cursor 自动生成
"""戏剧结论簇：同一冲突的「提出 / 回应」等同章只应出现一次。"""
from __future__ import annotations

import re
from typing import Any

# cluster_id → (label, patterns)
_CLUSTERS: dict[str, tuple[str, tuple[re.Pattern[str], ...]]] = {
    "divorce_proposal": (
        "对方提出退婚",
        (
            re.compile(r"解除.{0,6}婚约"),
            re.compile(r"提出退婚"),
            re.compile(r"恳求?萧族长.{0,12}解除"),
        ),
    ),
    "divorce_response": (
        "主角对退婚的回应（拒收/撕约/三年之约等）",
        (
            re.compile(r"三年之约"),
            re.compile(r"三年之后?.{0,12}云岚宗"),
            re.compile(r"莫欺少年穷"),
            re.compile(r"撕.{0,8}(?:婚约|信函|休书)"),
            re.compile(r"拒收.{0,12}(?:补偿|丹药|施舍)"),
            re.compile(r"不需要你的施舍"),
            re.compile(r"休书"),
            re.compile(r"这婚.{0,6}退就退"),
            re.compile(r"当面说清楚"),
        ),
    ),
}


def find_resolution_clusters(text: str) -> set[str]:
    """正文或 beat 文本命中哪些结论簇。"""
    found: set[str] = set()
    if not text:
        return found
    for cid, (_, patterns) in _CLUSTERS.items():
        if any(p.search(text) for p in patterns):
            found.add(cid)
    return found


def cluster_labels(cluster_ids: set[str]) -> str:
    if not cluster_ids:
        return ""
    parts = [_CLUSTERS[c][0] for c in cluster_ids if c in _CLUSTERS]
    return "、".join(parts)


def allowed_clusters_for_beat(beat: dict[str, Any]) -> set[str] | None:
    """本 Beat 允许在正文中详写的结论簇；None 表示不做硬限制。"""
    blob = " ".join(
        str(beat.get(k) or "")
        for k in ("title", "purpose", "openingHook", "closingHook", "notes")
    )
    has_response = find_resolution_clusters(blob) & {"divorce_response"}
    has_proposal = find_resolution_clusters(blob) & {"divorce_proposal"}
    if has_response and not has_proposal:
        return {"divorce_response"}
    if has_proposal and not has_response:
        return {"divorce_proposal"}
    return None


def check_beat_scope_bleed(
    scene: dict[str, Any],
    beat: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """场景正文是否写出超出本 Beat 分工的「结论」。"""
    if not beat:
        return []
    body = scene.get("body") or ""
    allowed = allowed_clusters_for_beat(beat)
    if allowed is None:
        return []
    found = find_resolution_clusters(body)
    illegal = found - allowed
    if not illegal:
        return []
    sid = scene.get("id", "?")
    return [{
        "severity": "must",
        "category": "continuity",
        "ruleId": "R-BEAT-SCOPE-BLEED-01",
        "message": (
            f"场景 {sid} 的 Beat 分工为「{cluster_labels(allowed)}」，"
            f"但正文出现不应由本场景承担的「{cluster_labels(illegal)}」。"
            f"请将回应/撕约/三年之约等留给后续 Beat，本场景只写到 Beat.closingHook。"
        ),
        "createdBy": "skill:check_beat_scope_bleed",
        "location": {"type": "scene", "ref": sid},
    }]


def check_duplicate_resolution_across_scenes(
    scenes: list[dict[str, Any]],
    *,
    beats_by_id: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """同章多场景是否重复同一戏剧结论。"""
    beats_by_id = beats_by_id or {}
    issues: list[dict[str, Any]] = []

    def _order_key(s: dict[str, Any]) -> tuple[int, str]:
        b = beats_by_id.get(s.get("beatId") or "") or {}
        return int(b.get("index") or 999), str(s.get("id") or "")

    seen: dict[str, str] = {}  # cluster_id -> first scene_id

    for scene in sorted(scenes, key=_order_key):
        sid = str(scene.get("id") or "?")
        found = find_resolution_clusters(scene.get("body") or "")
        for cid in found:
            if cid in seen and seen[cid] != sid:
                issues.append({
                    "severity": "must",
                    "category": "continuity",
                    "ruleId": "R-INTRA-CHAPTER-RESOLUTION-01",
                    "message": (
                        f"「{_CLUSTERS[cid][0]}」已在场景 {seen[cid]} 出现，"
                        f"场景 {sid} 不应再次完整描写同一戏剧结论。"
                    ),
                    "createdBy": "skill:check_intra_chapter_continuity",
                    "location": {"type": "scene", "ref": sid},
                })
            elif cid not in seen:
                seen[cid] = sid
    return issues
