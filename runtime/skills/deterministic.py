# 该文件由 Cursor 自动生成
"""确定性 skill：length_check / dialog_ratio_check。

这两个 skill 不调 LLM，纯 Python 统计。
"""
from __future__ import annotations

import re
import uuid
from typing import Any


def _new_issue_id() -> str:
    return f"iss-{uuid.uuid4().hex[:12]}"


def _count_words(text: str) -> int:
    """中文字数（去掉空白）。中文场景下，1 字符 = 1 字。"""
    return sum(1 for c in (text or "") if not c.isspace())


def length_check(
    scene_draft: dict[str, Any],
    beat: dict[str, Any] | None,
    *,
    soft_ratio: float = 0.30,
    hard_ratio: float = 0.50,
) -> list[dict[str, Any]]:
    """对比 SceneDraft.wordCount 与 Beat.expectedWords，超出比例则报 issue。

    - 偏离 > soft_ratio → should
    - 偏离 > hard_ratio → must
    """
    if not beat or not beat.get("expectedWords"):
        return []

    expected = float(beat["expectedWords"])
    if expected <= 0:
        return []

    actual = float(scene_draft.get("wordCount") or _count_words(scene_draft.get("body", "")))
    diff = actual - expected
    ratio = abs(diff) / expected

    if ratio < soft_ratio:
        return []

    severity = "must" if ratio >= hard_ratio else "should"
    direction = "超出" if diff > 0 else "不足"
    msg = (
        f"场景字数 {int(actual)} 字，预期 {int(expected)} 字，{direction} {int(ratio*100)}%。"
        f"（阈值：>{int(soft_ratio*100)}% 提示，>{int(hard_ratio*100)}% 警告）"
    )
    suggestion = (
        f"建议{'精简次要描写、合并相邻段' if diff > 0 else '补足关键节拍 / 加深情绪细节'}，"
        f"使其回到 {int(expected*0.8)}-{int(expected*1.2)} 字区间。"
    )

    return [
        {
            "id": _new_issue_id(),
            "severity": severity,
            "category": "pacing",
            "ruleId": "internal-length-check",
            "message": msg,
            "suggestion": suggestion,
            "autoFixable": False,
            "createdBy": "skill:length_check",
            "location": {
                "type": "scene",
                "ref": scene_draft.get("id", "?"),
            },
        }
    ]


# 匹配中文常用对白引号 + 直接引语
# “…” ‘…’ 「…」 『…』 以及 ASCII "..." 单行内的对白
_DIALOG_PATTERNS = [
    re.compile(r"“([^”]+)”"),
    re.compile(r"‘([^’]+)’"),
    re.compile(r"「([^」]+)」"),
    re.compile(r"『([^』]+)』"),
]


def _extract_dialog_chars(text: str) -> int:
    total = 0
    for p in _DIALOG_PATTERNS:
        for m in p.finditer(text or ""):
            total += _count_words(m.group(1))
    return total


def dialog_ratio_check(
    scene_draft: dict[str, Any],
    style_profile: dict[str, Any] | None,
    *,
    default_target: float = 0.40,
    soft_tol: float = 0.20,
    hard_tol: float = 0.40,
    monologue_threshold: float = 0.05,
) -> list[dict[str, Any]]:
    """检查对白比例是否在 StyleProfile.constraints.dialogue.targetRatio ± 容差内。

    - 偏离 > soft_tol → should
    - 偏离 > hard_tol → must
    - **独白场景豁免**：当 ratio < monologue_threshold（默认 5%）时，视为「内心独白型场景」，
      降级为 nice 级（仅提示），避免开场 / 内心戏被误报 must。
      理由：场景类型由 BeatPlanner 决定，dialog ratio 默认 40% 是「全章平均」目标，
      对单个独白场景做严格审查容易把节奏正常的内心戏当成 must 级错误。
    """
    text = scene_draft.get("body") or ""
    total = _count_words(text)
    if total < 100:
        return []

    target = default_target
    if style_profile:
        constraints = style_profile.get("constraints") or {}
        dialogue = constraints.get("dialogue") or {}
        t = dialogue.get("targetRatio")
        if isinstance(t, (int, float)):
            target = float(t)

    dialog_chars = _extract_dialog_chars(text)
    ratio = dialog_chars / max(total, 1)
    diff = ratio - target

    if abs(diff) < soft_tol:
        return []

    # 独白型场景豁免
    if ratio < monologue_threshold and diff < 0:
        severity = "nice"
        msg = (
            f"场景对白占比 {ratio*100:.1f}%（< {monologue_threshold*100:.0f}%），\n"
            f"判定为内心独白 / 环境描写型场景，已豁免硬性对白比例考核。\n"
            f"提示：全章平均仍建议靠近 {target*100:.0f}%，请在其他场景多安排对话。"
        )
        suggestion = (
            "若刻意是独白场景（如新角色出场、人物自省），可忽略本条。\n"
            "否则可在场景中加入 1-2 句关键对白或他人的口头提示，让人物关系更立体。"
        )
    else:
        severity = "must" if abs(diff) >= hard_tol else "should"
        direction = "偏高" if diff > 0 else "偏低"
        msg = (
            f"场景对白占比 {ratio*100:.1f}%，目标 {target*100:.0f}%，{direction} "
            f"{abs(diff)*100:.1f} 个百分点。"
        )
        suggestion = (
            "建议{}。".format(
                "减少对白、扩写场景描写或角色内心独白"
                if diff > 0
                else "增加角色对白以推动冲突、提升节奏"
            )
        )
    return [
        {
            "id": _new_issue_id(),
            "severity": severity,
            "category": "pacing",
            "ruleId": "internal-dialog-ratio",
            "message": msg,
            "suggestion": suggestion,
            "autoFixable": False,
            "createdBy": "skill:dialog_ratio_check",
            "location": {
                "type": "scene",
                "ref": scene_draft.get("id", "?"),
            },
        }
    ]
