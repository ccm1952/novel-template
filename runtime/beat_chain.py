# 该文件由 Cursor 自动生成
"""Beat 链校验：相邻 beat 的 hook 衔接、时间跳跃、动作重复（规划层）。"""
from __future__ import annotations

import re
from typing import Any

from .dramatic_resolution import (
    allowed_clusters_for_beat,
    cluster_labels,
    find_resolution_clusters,
)

# 进场 / 到场类动作（同章相邻 beat 不应重复）
_ENTRY_RE = re.compile(
    r"(?:从侧门|走|步|踏|推|闯|进|入|踏入|步入|走进|来到).{0,12}"
    r"(?:议事厅|大厅|前厅|厅中|厅内|厅里|堂内)"
)

_TIME_SKIP_MARKERS = re.compile(
    r"(?:[三两\d]+日后|翌日|次日|三天后|数日后|不日将|将亲自登门)"
)

def _story_day(story_time: str) -> str:
    st = (story_time or "").strip()
    if "T" in st:
        return st.split("T", 1)[0]
    return st[:10] if len(st) >= 10 else st


def has_entry_action(text: str) -> bool:
    return bool(_ENTRY_RE.search(text or ""))


def _beat_text(beat: dict[str, Any]) -> str:
    parts = [
        beat.get("title") or "",
        beat.get("purpose") or "",
        beat.get("openingHook") or "",
        beat.get("closingHook") or "",
        beat.get("notes") or "",
    ]
    return " ".join(parts)


def check_beat_hook_chain(beats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """校验 Beat[] 的 hook 链，返回 issue 列表（severity: must / should）。"""
    issues: list[dict[str, Any]] = []
    if len(beats) < 2:
        return issues

    ordered = sorted(beats, key=lambda b: int(b.get("index") or 0))

    for i in range(len(ordered) - 1):
        prev = ordered[i]
        curr = ordered[i + 1]
        prev_id = prev.get("id", f"beat-{i+1}")
        curr_id = curr.get("id", f"beat-{i+2}")
        p_close = (prev.get("closingHook") or "").strip()
        c_open = (curr.get("openingHook") or "").strip()

        # 1) 相邻 hook 重复「进场」
        if p_close and c_open and has_entry_action(p_close) and has_entry_action(c_open):
            issues.append(_issue(
                "must",
                f"Beat `{prev_id}` closingHook 与 `{curr_id}` openingHook 均含「进场」动作，"
                f"SceneWriter 会重复写「萧炎入厅」。应改为：上一 beat 止于门外/闻声，"
                f"或下一 beat 从「已在厅内」写起。",
                beat_id=curr_id,
                rule_id="R-BEAT-HOOK-ENTRY-01",
            ))

        # 2) 前文标明「N日后」但下一 beat storyTime 仍为同日
        prev_blob = _beat_text(prev)
        if _TIME_SKIP_MARKERS.search(prev_blob):
            pd = _story_day(str(prev.get("storyTime") or ""))
            nd = _story_day(str(curr.get("storyTime") or ""))
            if pd and nd and pd == nd:
                issues.append(_issue(
                    "must",
                    f"Beat `{prev_id}` 含「日后/登门」等时间跳跃提示，"
                    f"但 `{curr_id}` storyTime 仍为同日（{nd}）。"
                    f"请将下一 beat 的 storyTime 后移，或在 openingHook 写明「三日后」且正文有过渡。",
                    beat_id=curr_id,
                    rule_id="R-BEAT-TIME-SKIP-01",
                ))

        # 3) closing 与 opening 叙事目的高度重叠（同一句「提出退婚」）
        if _hooks_overlap_semantically(p_close, c_open):
            issues.append(_issue(
                "should",
                f"Beat `{prev_id}` closing 与 `{curr_id}` opening 可能重复同一戏剧瞬间，"
                f"检查是否应合并 beat 或改写 hook 分工。",
                beat_id=curr_id,
                rule_id="S-BEAT-HOOK-OVERLAP-01",
            ))

        # 3b) 相邻 Beat 均分配「主角回应退婚」类结论
        prev_res = find_resolution_clusters(_beat_text(prev))
        curr_res = find_resolution_clusters(_beat_text(curr))
        overlap = prev_res & curr_res & {"divorce_response"}
        if overlap:
            issues.append(_issue(
                "must",
                f"Beat `{prev_id}` 与 `{curr_id}` 均含「主角对退婚的回应」分工，"
                f"会导致相邻两场景重复写撕约/三年之约。请合并为一个 Beat 或把 `{curr_id}` "
                f"改为余波/离场。",
                beat_id=curr_id,
                rule_id="R-BEAT-RESOLUTION-DUP-01",
            ))
        # 前 beat closing 已含回应，后 beat 又写回应
        if "divorce_response" in find_resolution_clusters(p_close) and "divorce_response" in curr_res:
            issues.append(_issue(
                "must",
                f"Beat `{prev_id}` closingHook 已含退婚回应，"
                f"`{curr_id}` 不应再分配回应类 purpose。",
                beat_id=curr_id,
                rule_id="R-BEAT-RESOLUTION-DUP-01",
            ))

    # 4) 同一 purpose 关键词在多个 beat 重复（如都写「提出退婚」）
    purposes = [(b.get("id"), b.get("purpose") or "") for b in ordered]
    for j, (id_a, pa) in enumerate(purposes):
        for id_b, pb in purposes[j + 1:]:
            if _purpose_redundant(pa, pb):
                sev = "must" if _purpose_redundant_strict(pa, pb) else "should"
                issues.append(_issue(
                    sev,
                    f"Beat `{id_a}` 与 `{id_b}` purpose 高度重叠（可能把同一冲突写了两遍）。",
                    beat_id=id_b,
                    rule_id="S-BEAT-PURPOSE-OVERLAP-01",
                ))

    return issues


def _hooks_overlap_semantically(close: str, open_: str) -> bool:
    if not close or not open_:
        return False
    keywords = ("退婚", "解除婚约", "提出", "步入厅", "走进议事厅")
    hits = sum(1 for k in keywords if k in close and k in open_)
    return hits >= 2


def _purpose_redundant(a: str, b: str) -> bool:
    if not a or not b:
        return False
    keys = ("提出解除婚约", "当众提出退婚", "退婚", "立下三年之约", "撕毁婚约", "拒收补偿")
    for k in keys:
        if k in a and k in b:
            return True
    if find_resolution_clusters(a) & find_resolution_clusters(b):
        return True
    return False


def _purpose_redundant_strict(a: str, b: str) -> bool:
    """回应类 purpose 重复 → must。"""
    resp_keys = ("立下三年之约", "撕毁婚约", "拒收补偿", "少年之誓", "引爆核心冲突")
    return any(k in a and k in b for k in resp_keys)


def build_hook_handoff_directive(
    prev_beat: dict[str, Any] | None,
    beat: dict[str, Any],
) -> str:
    """drafting 时根据相邻 beat hook 生成衔接修正指令。"""
    if not prev_beat:
        return ""
    p_close = (prev_beat.get("closingHook") or "").strip()
    c_open = (beat.get("openingHook") or "").strip()
    lines: list[str] = []

    if p_close and c_open and has_entry_action(p_close) and has_entry_action(c_open):
        lines.append(
            "**衔接修正（强制）**：上一 Beat 收尾已写「进场/入厅」，"
            "本 Beat openingHook 虽含进门，但正文必须从**角色已在厅内**的状态接续，"
            "**禁止**再次描写推门、步入、走进议事厅。"
        )

    prev_blob = _beat_text(prev_beat)
    if _TIME_SKIP_MARKERS.search(prev_blob):
        pd = _story_day(str(prev_beat.get("storyTime") or ""))
        nd = _story_day(str(beat.get("storyTime") or ""))
        if pd and nd and pd == nd:
            lines.append(
                "**时间过渡（强制）**：前序 Beat 已暗示「日后/登门」等跨日情节，"
                "本场景正文开头须用 1–3 句交代时间流逝（如「三日后」），"
                "不可直接续写同日无缝场景。"
            )

    allowed = allowed_clusters_for_beat(beat) if beat else None
    if allowed == {"divorce_proposal"}:
        lines.append(
            "**分工约束（强制）**：本 Beat 只写「对方提出退婚 / 施压 / 羞辱」，"
            "**禁止**写萧炎撕约、三年之约、莫欺少年穷、拒收丹药——那些属于下一 Beat。"
        )
    if allowed == {"divorce_response"}:
        lines.append(
            "**分工约束（强制）**：本 Beat 只写「主角回应退婚」；"
            "若前序场景已写过撕约/三年之约，本场景只写余波或离场，**禁止复述**。"
        )

    prev_res = find_resolution_clusters(_beat_text(prev_beat))
    if "divorce_response" in prev_res:
        lines.append(
            f"**前序 Beat 已含回应类情节（{cluster_labels(prev_res)}）**；"
            "本场景不得再次完整演出对退婚的处理。"
        )
    return "\n".join(lines)


def format_beat_chain_issues(issues: list[dict[str, Any]]) -> str:
    if not issues:
        return ""
    lines = ["Beat 链校验："]
    for iss in issues:
        sev = iss.get("severity", "?")
        lines.append(f"- [{sev}] {iss.get('message', '')}")
    return "\n".join(lines)


def _issue(
    severity: str,
    message: str,
    *,
    beat_id: str,
    rule_id: str,
) -> dict[str, Any]:
    return {
        "severity": severity,
        "ruleId": rule_id,
        "message": message,
        "beatId": beat_id,
        "createdBy": "beat_chain",
    }
