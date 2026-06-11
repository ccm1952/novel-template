# 该文件由 Cursor 自动生成
"""章内场景链：drafting 时向前序场景传递上下文，约束 Beat 边界。"""
from __future__ import annotations

import re
from typing import Any

from .beat_chain import has_entry_action
from .dramatic_resolution import cluster_labels, find_resolution_clusters

PRIOR_TAIL_CHARS = 600
PRIOR_SUMMARY_CHARS = 280


def excerpt_tail(text: str, max_chars: int = PRIOR_TAIL_CHARS) -> str:
    """取正文末尾片段，供下一场景承接。"""
    text = (text or "").strip()
    if len(text) <= max_chars:
        return text
    return "…" + text[-max_chars:]


def summarize_scene_for_chain(
    draft: dict[str, Any],
    beat: dict[str, Any] | None,
) -> str:
    """已写场景的一行摘要，列入本章前序链。"""
    bid = beat.get("id", "?") if beat else "?"
    title = ""
    if beat:
        title = (beat.get("title") or beat.get("purpose") or "")[:48]
    body = (draft.get("body") or "").strip()
    snippet = body[:PRIOR_SUMMARY_CHARS]
    if len(body) > PRIOR_SUMMARY_CHARS:
        snippet += "…"
    closing = (beat.get("closingHook") or "").strip() if beat else ""
    return (
        f"- {draft.get('id', '?')}（beat {bid}"
        f"{f'「{title}」' if title else ''}）"
        f"收尾：{closing or '（无 closingHook）'}；已发生：{snippet}"
    )


def format_prior_scenes_block(summaries: list[str]) -> str:
    if not summaries:
        return "（本章尚无已写场景——你是本章第一个场景。）"
    return "\n".join(summaries)


def detect_completed_events(
    prior_summaries: list[str],
    previous_tail: str,
) -> list[str]:
    """从前序场景文本推断已完成、不可重复的主事件。"""
    blob = "\n".join(prior_summaries) + "\n" + (previous_tail or "")
    events: list[str] = []
    if re.search(r"斗之气[：:]\s*三段", blob):
        events.append("萧炎测验结果「斗之气：三段」已在前序场景揭示——本场景不得再次按碑出结果")
    if re.search(r"斗者[：:]", blob) and "回忆" not in blob[:200]:
        pass  # 回忆中的斗者不算当前测验
    if any(kw in blob for kw in ("测验结束", "离开广场", "走出广场", "转身离开")):
        events.append("萧炎测验流程已结束或已离场——勿再写排队测验、按碑测验")
    if re.search(r"按.{0,8}石碑", blob) and re.search(r"斗之气[：:]", blob):
        if "不得再次" not in "".join(events):
            events.append("「按魔石碑→显示斗之气段位」已在前序场景完成")
    if has_entry_action(blob):
        events.append(
            "主角/视点角色已进入议事厅（或同类厅堂）——本场景禁止再次描写推门、步入、走进厅内"
        )
    if re.search(r"[三两\d]+日后|三天后|翌日", blob):
        events.append(
            "前序已出现「日后/翌日」时间跳跃——本场景开头须交代时间过渡，不可无缝续写同日瞬间"
        )
    res = find_resolution_clusters(blob)
    if "divorce_response" in res:
        events.append(
            f"前序场景已完成「{cluster_labels({'divorce_response'})}」——"
            "禁止再次写撕约/三年之约/莫欺少年穷/拒收补偿"
        )
    if "divorce_proposal" in res and "divorce_response" not in res:
        events.append(
            "前序场景已写「提出退婚」——若本 Beat 分工为回应，只写回应；"
            "若本 Beat 仍为铺垫，勿重复纳兰嫣然提退婚"
        )
    return events


def format_completed_events_block(events: list[str]) -> str:
    if not events:
        return "（无前序已完成主事件）"
    return "\n".join(f"- {e}" for e in events)


def build_beat_boundary_block(
    beat: dict[str, Any],
    *,
    is_first: bool,
    hook_handoff: str = "",
) -> str:
    """本 Beat 的起止边界说明，写入 SceneWriter prompt。"""
    opening = (beat.get("openingHook") or "").strip()
    closing = (beat.get("closingHook") or "").strip()
    purpose = (beat.get("purpose") or beat.get("title") or "").strip()
    beat_idx = int(beat.get("index") or 1)
    lines = [
        f"- 本场景**只写**当前 Beat 的叙事目的，不要写完整个章节：{purpose or '（见 Beat）'}",
    ]
    if opening:
        lines.append(
            f"- **开场锚点**（正文从此处起笔，或紧接上一场景结尾自然衔接）：{opening}"
        )
    elif is_first:
        lines.append("- 本章首个场景：从 Beat 自然开场。")
    else:
        lines.append(
            "- 必须紧接「上一场景正文末尾」继续；**禁止**回头重演上一场景已发生的主事件。"
        )
    if closing:
        lines.append(
            f"- **收尾锚点**（正文须落在此状态即停笔，不要写到下一 Beat）：{closing}"
        )
    else:
        lines.append("- 在 Beat.purpose 完成处收束，勿侵入下一 Beat 的情节。")

    # beat-01 常见模式：closing 止于「按碑」，结果留给下一场景
    if beat_idx == 1 and closing and "按" in closing and "石碑" in closing:
        if "三段" not in closing and "斗之气" not in closing:
            lines.append(
                "- **分段约束**：本场景止于手掌按上石碑（或刚贴上），"
                "**禁止**写出石碑显示的段位数字（留给下一场景）。"
            )
    if beat_idx >= 2 and opening and re.search(r"斗之气[：:]\s*三段", opening):
        lines.append(
            "- 若前序场景**未**写出段位，本场景从 openingHook 揭示「三段」；"
            "若前序**已**写出，则从众人反应/屈辱/离场写起，**禁止**再按碑重测。"
        )
    if hook_handoff:
        lines.append(hook_handoff)
    return "\n".join(lines)
