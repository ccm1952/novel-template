# 该文件由 Cursor 自动生成
"""跨章一致性 / 终审用 skill（Stage 5 qa）。

全部纯程序化（无 LLM），便于在 qa 阶段快速跑出可复算的结果。
每个 skill 返回统一三元组：
    {
        "score":  float in [0, 1],   # 该维度得分；缺数据时给 0.5
        "issues": list[dict],         # Issue 数组（无 id；调用方补 UUID）
        "stats":  dict[str, Any],     # 内部统计，便于在 qa 报告里展示
    }
"""
from __future__ import annotations

from statistics import pstdev
from typing import Any

# ────────────────────────────────────────────────────────────
# 1) 结局可达性闭合
# ────────────────────────────────────────────────────────────


def check_ending_closure(
    *,
    outline: dict[str, Any],
    current_snapshot: dict[str, Any],
    characters: list[dict[str, Any]],
) -> dict[str, Any]:
    """检查 outline.ending 是否被实际故事达成。

    判定三件事：
    1. ending.nodeId 是否在 completedOutlineNodeIds 里；
    2. 所有 keyNode（nodes[i].isKeyNode 或 keyNode=true）是否都已完成；
    3. ending.characterEndStates 列出的角色是否都还在 snapshot.characters 里（没"消失"）。

    分值规则：上述三项各占 1/3。
    """
    issues: list[dict[str, Any]] = []
    ending = outline.get("ending") or {}
    nodes = outline.get("nodes") or outline.get("plotPoints") or []
    completed_node_ids = set(current_snapshot.get("completedOutlineNodeIds") or [])
    snap_chars = current_snapshot.get("characters") or {}

    if not ending:
        return {
            "score": 0.0,
            "issues": [{
                "severity": "must", "category": "fact", "ruleId": "Q-ENDING-01",
                "message": "outline.ending 缺失，无法做结局闭合校验。",
                "location": {"type": "global", "ref": "outline.ending"},
            }],
            "stats": {"hasEnding": False},
        }

    # 1) ending node 是否完成
    ending_node_id = ending.get("nodeId", "")
    ending_node_done = ending_node_id in completed_node_ids
    if not ending_node_done:
        issues.append({
            "severity": "critical", "category": "fact", "ruleId": "Q-ENDING-01",
            "message": f"结局节点 `{ending_node_id}` 未出现在 completedOutlineNodeIds 中，"
                       f"说明终章未被识别为已完成。",
            "location": {"type": "global", "ref": f"outline.ending.nodeId={ending_node_id}"},
            "suggestion": "确认终章已 PERSISTED 且对应 outlineNodeId 已被 SceneWriter "
                          "或 chapter_confirmed 事件标记为完成。",
        })

    # 2) keyNode 覆盖率
    key_node_ids = [
        n.get("id") for n in nodes
        if (n.get("isKeyNode") is True or n.get("keyNode") is True) and n.get("id")
    ]
    if key_node_ids:
        missing_key_nodes = [nid for nid in key_node_ids if nid not in completed_node_ids]
        for nid in missing_key_nodes:
            issues.append({
                "severity": "must", "category": "fact", "ruleId": "Q-ENDING-02",
                "message": f"关键节点 `{nid}` 未完成。",
                "location": {"type": "global", "ref": f"outline.nodes[{nid}]"},
                "suggestion": "通过对应章节的 SceneWriter / chapter_confirmed 事件推进。",
            })
        key_node_completion = (
            (len(key_node_ids) - len(missing_key_nodes)) / len(key_node_ids)
        )
    else:
        key_node_completion = 1.0  # 没有 keyNode 标记，视为不扣分

    # 3) characterEndStates 的角色是否还存在 / 状态对得上
    end_states = ending.get("characterEndStates") or []
    missing_chars: list[str] = []
    char_ids_in_bible = {c.get("id") for c in characters if c.get("id")}
    for es in end_states:
        cid = es.get("characterId", "")
        # 必须出现在 bible 且没有从 snapshot.characters 中"消失"
        if cid not in char_ids_in_bible:
            missing_chars.append(cid)
            issues.append({
                "severity": "must", "category": "fact", "ruleId": "Q-ENDING-03",
                "message": f"结局状态指向 `{cid}`，但该角色不在 bible/characters/ 中。",
                "location": {"type": "global", "ref": f"outline.ending.characterEndStates[{cid}]"},
            })
            continue
        if cid not in snap_chars:
            missing_chars.append(cid)
            issues.append({
                "severity": "should", "category": "fact", "ruleId": "Q-ENDING-03",
                "message": f"结局状态指向 `{cid}`，但 snapshot.characters 中没有该角色"
                           f"（可能从未被事件触达）。",
                "location": {"type": "global", "ref": f"snapshot.characters.{cid}"},
            })
    char_state_ok = (
        1.0 if not end_states else
        (len(end_states) - len(missing_chars)) / len(end_states)
    )

    # 综合分数：三项均权
    score = round(
        (float(ending_node_done) + key_node_completion + char_state_ok) / 3.0,
        3,
    )
    return {
        "score": score,
        "issues": issues,
        "stats": {
            "endingNodeId": ending_node_id,
            "endingNodeCompleted": ending_node_done,
            "keyNodesTotal": len(key_node_ids),
            "keyNodesCompleted": len(key_node_ids) - len(
                [n for n in key_node_ids if n not in completed_node_ids]
            ),
            "endStatesTotal": len(end_states),
            "endStatesMissing": len(missing_chars),
        },
    }


# ────────────────────────────────────────────────────────────
# 2) 伏笔回收
# ────────────────────────────────────────────────────────────


def check_foreshadow_closure(
    *,
    events: list[dict[str, Any]],
    outline: dict[str, Any],
    current_snapshot: dict[str, Any],
) -> dict[str, Any]:
    """检查所有 foreshadow_opened 是否都有对应 foreshadow_closed。

    白名单：outline.acceptableOpenHooks 列出的 hookId 允许不关闭。

    score = 1.0 - 未关闭非白名单数 / 总开启数（无 foreshadow 时 1.0）
    """
    issues: list[dict[str, Any]] = []
    opened_hooks: dict[str, dict[str, Any]] = {}
    closed_hook_ids: set[str] = set()
    for ev in events:
        kind = ev.get("kind", "")
        # hookId 在 source_refs.hookId 里
        refs = ev.get("sourceRefs") or {}
        hook_id = refs.get("hookId") or refs.get("foreshadowId")
        if kind == "foreshadow_opened" and hook_id:
            opened_hooks[hook_id] = ev
        elif kind == "foreshadow_closed" and hook_id:
            closed_hook_ids.add(hook_id)

    # 兼容：从 snapshot.world.openHooks 也补充一份（如果事件层没记录但 snapshot 已经物化）
    snap_open = (current_snapshot.get("world") or {}).get("openHooks") or []
    for h in snap_open:
        hid = h.get("id")
        if hid and hid not in opened_hooks:
            opened_hooks[hid] = {"sourceRefs": {"hookId": hid}, "summary": h.get("description")}

    acceptable_ids = {
        h.get("hookId") for h in (outline.get("acceptableOpenHooks") or [])
        if h.get("hookId")
    }
    unclosed_blacklist = [
        hid for hid in opened_hooks
        if hid not in closed_hook_ids and hid not in acceptable_ids
    ]
    for hid in unclosed_blacklist:
        ev = opened_hooks[hid]
        issues.append({
            "severity": "should", "category": "fact", "ruleId": "Q-FORESHADOW-01",
            "message": f"伏笔 `{hid}` 未被回收（且不在 outline.acceptableOpenHooks 白名单）。",
            "location": {"type": "global", "ref": f"foreshadow:{hid}"},
            "suggestion": "在终章前安排对应 foreshadow_closed 事件，或将该 hook 加入"
                          " outline.acceptableOpenHooks（说明开放伏笔的理由）。",
            "evidence": [{"kind": "event", "ref": str(ev.get("id", hid))}],
        })

    total = len(opened_hooks)
    if total == 0:
        score = 1.0  # 没有伏笔 = 不扣分（短篇常态）
    else:
        score = round(1.0 - len(unclosed_blacklist) / total, 3)

    return {
        "score": score,
        "issues": issues,
        "stats": {
            "opened": total,
            "closed": len(closed_hook_ids),
            "acceptableOpen": len(acceptable_ids),
            "unclosedBlacklist": len(unclosed_blacklist),
        },
    }


# ────────────────────────────────────────────────────────────
# 3) 全文角色弧线推进
# ────────────────────────────────────────────────────────────


def check_arc_progress_global(
    *,
    characters: list[dict[str, Any]],
    events: list[dict[str, Any]],
) -> dict[str, Any]:
    """检查每个 protagonist 的弧线（Character.modules.arc）是否在事件流中有所推进。

    判定：每个有 modules.arc.stages（或 modules.arc.points）的角色，至少有 1 条
    character_attribute_change / goal_status_change / relationship_label_change 事件
    指向该角色（被认为是弧线推进的最小证据）。

    短篇里这是最现实的可程序化检查；deep 模式才会用 LLM 做语义对照。
    """
    issues: list[dict[str, Any]] = []
    protag_ids = [
        c.get("id") for c in characters
        if c.get("id") and (
            (c.get("role") in ("protagonist", "deuteragonist", "antagonist"))
            or (c.get("kind") == "protagonist")
            or _has_arc(c)
        )
    ]
    if not protag_ids:
        # 没主角标记 → 退化为"所有 characters 都要被事件触达至少一次"
        protag_ids = [c.get("id") for c in characters if c.get("id")]

    if not protag_ids:
        return {"score": 1.0, "issues": [], "stats": {"protagCount": 0}}

    arc_evidence_kinds = {
        "character_attribute_change", "goal_status_change",
        "relationship_label_change", "knowledge_acquired",
        "social_status_change", "wealth_level_change",
    }

    touched: dict[str, int] = {cid: 0 for cid in protag_ids}
    for ev in events:
        if ev.get("kind") not in arc_evidence_kinds:
            continue
        refs = ev.get("sourceRefs") or {}
        cid = refs.get("characterId") or refs.get("targetCharacterId")
        if cid and cid in touched:
            touched[cid] += 1
        # 也兼容 consequences[].path 形如 characters/<cid>/...
        for cons in ev.get("consequences") or []:
            path = cons.get("path", "")
            for ptag in protag_ids:
                if f"characters/{ptag}/" in path or path.endswith(f"characters/{ptag}"):
                    touched[ptag] += 1

    cold_ids = [cid for cid, n in touched.items() if n == 0]
    for cid in cold_ids:
        issues.append({
            "severity": "should", "category": "character_voice", "ruleId": "Q-ARC-01",
            "message": f"主要角色 `{cid}` 在 events.jsonl 中找不到任何弧线推进事件"
                       f"（character_attribute_change / goal_status_change 等）。",
            "location": {"type": "global", "ref": f"characters/{cid}"},
            "suggestion": "在相应章节为该角色追加至少一次状态 / 目标 / 关系 / 知识变化事件，"
                          "或让 SceneWriter / ContinuityChecker 重跑以补落事件。",
        })

    score = round(
        (len(protag_ids) - len(cold_ids)) / len(protag_ids),
        3,
    )
    return {
        "score": score,
        "issues": issues,
        "stats": {
            "protagCount": len(protag_ids),
            "touched": {cid: n for cid, n in touched.items() if n > 0},
            "coldIds": cold_ids,
        },
    }


def _has_arc(character: dict[str, Any]) -> bool:
    """character 是否声明了 arc 模块（任意已知拓扑）。"""
    mods = character.get("modules") or {}
    arc = mods.get("arc") if isinstance(mods, dict) else None
    if isinstance(arc, dict):
        return bool(arc.get("stages") or arc.get("points") or arc.get("transitions"))
    return False


# ────────────────────────────────────────────────────────────
# 4) 全文风格统一性
# ────────────────────────────────────────────────────────────


def check_style_consistency(
    *,
    chapter_ai_validations: list[dict[str, Any]],
    threshold_stdev: float = 0.15,
) -> dict[str, Any]:
    """检查各章风格 overall 的离散度。

    每个 chapter 的 ai-validation.json 是 GateDecision 结构，章节风格平均分落在
    `score.overall`（由 ai_validation stage 写入）。这里把每章一个分聚成数列，算 stdev。

    超过 threshold_stdev 视为风格漂移。
    """
    issues: list[dict[str, Any]] = []
    per_chapter: list[tuple[str, float]] = []
    for v in chapter_ai_validations:
        cid = (v.get("scope") or {}).get("chapterId") or v.get("chapterId") or "?"
        ov = (v.get("score") or {}).get("overall")
        if isinstance(ov, (int, float)):
            per_chapter.append((cid, float(ov)))

    if len(per_chapter) < 2:
        return {
            "score": 1.0, "issues": [],
            "stats": {"chapterCount": len(per_chapter), "perChapterMean": per_chapter},
        }

    means = [m for _, m in per_chapter]
    sd = pstdev(means)
    if sd > threshold_stdev:
        # 找出偏离均值最多的章节作为重点
        avg = sum(means) / len(means)
        outliers = sorted(per_chapter, key=lambda x: abs(x[1] - avg), reverse=True)[:2]
        outlier_label = ", ".join(f"{c}({m:.2f})" for c, m in outliers)
        issues.append({
            "severity": "should", "category": "style", "ruleId": "Q-STYLE-CONS-01",
            "message": f"各章风格 overall 标准差 {sd:.3f} > {threshold_stdev}，"
                       f"风格漂移明显（典型章节：{outlier_label}）。",
            "location": {"type": "global", "ref": "manuscript:style-consistency"},
            "suggestion": "考虑针对偏离章节重跑 Reviser，对齐 StyleProfile。",
        })

    # score：sd ≤ threshold → 满分；sd ≥ 2*threshold → 0 分；线性映射中间段
    if sd <= threshold_stdev:
        score = 1.0
    elif sd >= 2 * threshold_stdev:
        score = 0.0
    else:
        score = round(1.0 - (sd - threshold_stdev) / threshold_stdev, 3)

    return {
        "score": score,
        "issues": issues,
        "stats": {
            "chapterCount": len(per_chapter),
            "perChapterMean": [(c, round(m, 3)) for c, m in per_chapter],
            "stdev": round(sd, 4),
            "thresholdStdev": threshold_stdev,
        },
    }
