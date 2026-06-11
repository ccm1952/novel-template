# 该文件由 Cursor 自动生成
"""章内多场景时间线连续性（确定性 skill）。"""
from __future__ import annotations

import re
from typing import Any

from ..beat_chain import has_entry_action
from ..dramatic_resolution import check_duplicate_resolution_across_scenes

_RESULT_PATTERNS = (
    re.compile(r"斗之气[：:]\s*三段"),
    re.compile(r"石碑[^。]{0,24}三段"),
)

_PRESS_STONE = re.compile(r"按.{0,8}石碑|手掌.{0,12}碑")

_POST_TEST_KEYWORDS = ("回忆", "安慰", "落差", "散去", "薰儿")


def _scene_order_key(
    scene: dict[str, Any],
    beats_by_id: dict[str, dict[str, Any]],
) -> tuple[int, str]:
    beat = beats_by_id.get(scene.get("beatId") or "") or {}
    idx = int(beat.get("index") or 999)
    return idx, str(scene.get("id") or "")


def _make_issue(
    scene_id: str,
    severity: str,
    message: str,
    *,
    rule_id: str = "R-INTRA-CHAPTER-01",
) -> dict[str, Any]:
    return {
        "id": f"iss-intra-{scene_id}",
        "severity": severity,
        "category": "continuity",
        "ruleId": rule_id,
        "message": message,
        "createdBy": "skill:check_intra_chapter_continuity",
        "location": {"type": "scene", "ref": scene_id},
    }


def check_intra_chapter_continuity(
    scenes: list[dict[str, Any]],
    *,
    beats_by_id: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """检测同章多场景是否重复关键事件或时间倒流。"""
    if len(scenes) < 2:
        return []

    beats_by_id = beats_by_id or {}
    ordered = sorted(scenes, key=lambda s: _scene_order_key(s, beats_by_id))
    issues: list[dict[str, Any]] = []

    result_scene_ids: list[str] = []

    prev_body = ""
    prev_sid = ""

    for scene in ordered:
        sid = str(scene.get("id") or "?")
        body = scene.get("body") or ""
        beat = beats_by_id.get(scene.get("beatId") or "") or {}
        beat_idx = int(beat.get("index") or 0)
        purpose_blob = f"{beat.get('title', '')} {beat.get('purpose', '')}"

        # 相邻场景重复「进厅」
        if prev_body and has_entry_action(prev_body) and has_entry_action(body):
            issues.append(_make_issue(
                sid,
                "must",
                f"场景 {prev_sid} 与 {sid} 均描写「进入厅堂」，"
                "应只在首次进场时详写，下一场景从厅内状态接续。",
                rule_id="R-INTRA-CHAPTER-ENTRY-01",
            ))

        # 前场景有「日后」但本场景无时间过渡且同日情节无缝续写
        if prev_body and re.search(r"[三两\d]+日后|三天后|翌日", prev_body):
            head = body[:200]
            if not re.search(r"[三两\d]+日后|三天后|翌日|转眼|时光", head):
                issues.append(_make_issue(
                    sid,
                    "should",
                    f"场景 {prev_sid} 已提及跨日/「日后」，但 {sid} 开头未交代时间过渡。",
                    rule_id="S-INTRA-CHAPTER-TIME-01",
                ))

        has_result = any(p.search(body) for p in _RESULT_PATTERNS)
        has_press = bool(_PRESS_STONE.search(body))

        if has_result:
            result_scene_ids.append(sid)

        # 测验后的 beat 不应再完整「按碑→出三段」
        if beat_idx >= 3 and has_press and has_result:
            if any(kw in purpose_blob for kw in _POST_TEST_KEYWORDS):
                issues.append(_make_issue(
                    sid,
                    "must",
                    f"场景 {sid}（beat #{beat_idx}）应为测验后情节，"
                    "不应再次描写「按魔石碑→显示三段」。",
                ))

        if beat_idx >= 2 and ("测验还在继续" in body or "测验仍在进行" in body):
            issues.append(_make_issue(
                sid,
                "must",
                f"场景 {sid}：同章前序场景已完成萧炎测验，"
                "正文不应再写「测验还在继续」。",
            ))

        prev_body = body
        prev_sid = sid

    if len(result_scene_ids) > 1:
        issues.append(_make_issue(
            result_scene_ids[-1],
            "must",
            f"「斗之气：三段」测验结果在 {len(result_scene_ids)} 个场景中重复出现"
            f"（{', '.join(result_scene_ids)}）；同章通常只应揭示一次。",
        ))

    issues.extend(
        check_duplicate_resolution_across_scenes(ordered, beats_by_id=beats_by_id)
    )

    return issues
