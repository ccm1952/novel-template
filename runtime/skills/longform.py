# 该文件由 Cursor 自动生成
"""长篇一致性 skill（longform-continuity-auditor · final 模式）。

纯程序化实现 spec/skills 中的 deterministic 子集，返回与 cross_chapter.py 相同的三元组：
    {"score": float, "issues": list[dict], "stats": dict}
"""
from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

from ..events import replay_event_list

LONGFORM_CATEGORIES = frozenset({"novella", "novel"})

OFFSCREEN_EVENT_KINDS = frozenset({
    "offscreen_event", "time_skip", "location_travel",
    "character_exit", "character_introduced", "knowledge_acquired",
    "wealth_level_change", "social_status_change", "world_state_change",
    "character_attribute_change", "goal_status_change",
})

ARC_PROGRESS_EVENT_KINDS = frozenset({
    "character_introduced", "character_exit", "knowledge_acquired",
    "secret_revealed", "wealth_level_change", "social_status_change",
    "goal_status_change", "character_attribute_change",
})

ROLE_STAGNATION_THRESHOLDS: dict[str, int] = {
    "protagonist": 3,
    "deuteragonist": 4,
    "antagonist": 5,
    "foil": 5,
}

SUBPLOT_GAP_THRESHOLDS: dict[str, tuple[int, int]] = {
    "A": (4, 7),
    "B": (6, 10),
    "C": (8, 14),
}


def is_longform_length(length_category: str) -> bool:
    return length_category in LONGFORM_CATEGORIES


def build_snapshots_by_chapter(
    *,
    chapters: list[dict[str, Any]],
    events: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """按章累计重放事件，得到每章结束时的 WorldSnapshot。"""
    if not chapters:
        return {}

    ordered = sorted(chapters, key=lambda c: int(c.get("index") or 0))
    sorted_events = sorted(
        copy.deepcopy(events), key=lambda e: int(e.get("realIndex", 0)),
    )

    def _chapter_ids_for_event(ev: dict[str, Any]) -> set[str]:
        ids: set[str] = set()
        refs = ev.get("sourceRefs") or {}
        if refs.get("chapterId"):
            ids.add(str(refs["chapterId"]))
        for tag in ev.get("tags") or []:
            if isinstance(tag, str) and tag.startswith("chapter:"):
                part = tag.split(":", 1)[1]
                if part:
                    ids.add(part)
        return ids

    snapshots: dict[str, dict[str, Any]] = {}
    included_chapters: list[str] = []
    for ch in ordered:
        cid = ch["id"]
        included_chapters.append(cid)
        allowed = set(included_chapters)
        subset: list[dict[str, Any]] = []
        for ev in sorted_events:
            bound = _chapter_ids_for_event(ev)
            if not bound:
                subset.append(ev)
                continue
            if bound & allowed:
                subset.append(ev)
        snapshots[cid] = replay_event_list(copy.deepcopy(subset))
    return snapshots


def run_longform_final_audit(
    *,
    length_category: str,
    chapters: list[dict[str, Any]],
    outline: dict[str, Any],
    characters: list[dict[str, Any]],
    events: list[dict[str, Any]],
    project_root: Path | None = None,
    world_setting: dict[str, Any] | None = None,
    relationships: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """final 模式：跑全部长篇 skill 并汇总。"""
    from .longform_extra import (
        build_scene_index,
        chapter_word_counts,
        check_chapter_length_balance,
        check_death_permanence,
        check_location_travel,
        compute_relationship_decay,
        detect_worldbuilding_drip,
        load_chapter_texts,
    )

    root = project_root or Path(".")
    return _run_longform_audit(
        mode="final",
        length_category=length_category,
        chapters=chapters,
        outline=outline,
        characters=characters,
        events=events,
        project_root=root,
        world_setting=world_setting or {},
        relationships=relationships or [],
        target_chapter_id=None,
        build_scene_index=build_scene_index,
        chapter_word_counts=chapter_word_counts,
        check_chapter_length_balance=check_chapter_length_balance,
        check_death_permanence=check_death_permanence,
        check_location_travel=check_location_travel,
        compute_relationship_decay=compute_relationship_decay,
        detect_worldbuilding_drip=detect_worldbuilding_drip,
        load_chapter_texts=load_chapter_texts,
    )


def run_longform_window_audit(
    *,
    project_root: Path,
    chapter_id: str,
    length_category: str,
    chapters: list[dict[str, Any]],
    outline: dict[str, Any],
    characters: list[dict[str, Any]],
    events: list[dict[str, Any]],
    world_setting: dict[str, Any] | None = None,
    relationships: list[dict[str, Any]] | None = None,
    window_size: int = 5,
) -> dict[str, Any]:
    """window 模式：扫描截至 chapter_id 的最近 window_size 章。"""
    from .longform_extra import (
        build_scene_index,
        chapter_word_counts,
        check_chapter_length_balance,
        check_death_permanence,
        check_location_travel,
        compute_relationship_decay,
        detect_worldbuilding_drip,
        load_chapter_texts,
    )

    return _run_longform_audit(
        mode="window",
        length_category=length_category,
        chapters=chapters,
        outline=outline,
        characters=characters,
        events=events,
        project_root=project_root,
        world_setting=world_setting or {},
        relationships=relationships or [],
        target_chapter_id=chapter_id,
        window_size=window_size,
        build_scene_index=build_scene_index,
        chapter_word_counts=chapter_word_counts,
        check_chapter_length_balance=check_chapter_length_balance,
        check_death_permanence=check_death_permanence,
        check_location_travel=check_location_travel,
        compute_relationship_decay=compute_relationship_decay,
        detect_worldbuilding_drip=detect_worldbuilding_drip,
        load_chapter_texts=load_chapter_texts,
    )


def run_longform_incremental_audit(
    *,
    project_root: Path,
    chapter_id: str,
    length_category: str,
    chapters: list[dict[str, Any]],
    outline: dict[str, Any],
    characters: list[dict[str, Any]],
    events: list[dict[str, Any]],
    world_setting: dict[str, Any] | None = None,
    relationships: list[dict[str, Any]] | None = None,
    current_snapshot: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """incremental 模式：审计截至 target 章对前文的影响（Stage 3.5 后触发）。"""
    from .longform_extra import (
        build_scene_index,
        chapter_word_counts,
        check_chapter_length_balance,
        check_death_permanence,
        check_location_travel,
        compute_relationship_decay,
        detect_worldbuilding_drip,
        load_chapter_texts,
    )

    return _run_longform_audit(
        mode="incremental",
        length_category=length_category,
        chapters=chapters,
        outline=outline,
        characters=characters,
        events=events,
        project_root=project_root,
        world_setting=world_setting or {},
        relationships=relationships or [],
        target_chapter_id=chapter_id,
        current_snapshot=current_snapshot,
        build_scene_index=build_scene_index,
        chapter_word_counts=chapter_word_counts,
        check_chapter_length_balance=check_chapter_length_balance,
        check_death_permanence=check_death_permanence,
        check_location_travel=check_location_travel,
        compute_relationship_decay=compute_relationship_decay,
        detect_worldbuilding_drip=detect_worldbuilding_drip,
        load_chapter_texts=load_chapter_texts,
    )


def _run_longform_audit(
    *,
    mode: str,
    length_category: str,
    chapters: list[dict[str, Any]],
    outline: dict[str, Any],
    characters: list[dict[str, Any]],
    events: list[dict[str, Any]],
    project_root: Path,
    world_setting: dict[str, Any],
    relationships: list[dict[str, Any]],
    target_chapter_id: str | None,
    current_snapshot: dict[str, Any] | None = None,
    window_size: int = 5,
    build_scene_index: Any,
    chapter_word_counts: Any,
    check_chapter_length_balance: Any,
    check_death_permanence: Any,
    check_location_travel: Any,
    compute_relationship_decay: Any,
    detect_worldbuilding_drip: Any,
    load_chapter_texts: Any,
) -> dict[str, Any]:
    if not is_longform_length(length_category):
        return {
            "enabled": False,
            "skipped": True,
            "mode": mode,
            "reason": f"lengthCategory={length_category}，短篇不启用长篇审计",
            "skills": {},
        }

    ordered_all = sorted(chapters, key=lambda c: int(c.get("index") or 0))
    prefix: list[dict[str, Any]] = ordered_all

    if mode in ("incremental", "window") and target_chapter_id:
        prefix = []
        for ch in ordered_all:
            prefix.append(ch)
            if ch.get("id") == target_chapter_id:
                break
        else:
            return {
                "enabled": True,
                "skipped": True,
                "mode": mode,
                "reason": f"chapters.json 中找不到 {target_chapter_id}",
                "skills": {},
            }

    if mode == "window":
        ordered = prefix[-window_size:] if len(prefix) > window_size else list(prefix)
        snapshot_chapters = prefix
    elif mode == "incremental":
        ordered = prefix
        snapshot_chapters = prefix
    else:
        ordered = ordered_all
        snapshot_chapters = ordered_all

    snapshots = build_snapshots_by_chapter(chapters=snapshot_chapters, events=events)
    missing = [c["id"] for c in ordered if c.get("id") and c["id"] not in snapshots]
    if len(ordered) >= 2 and not snapshots:
        return {
            "enabled": True,
            "skipped": True,
            "mode": mode,
            "reason": "无法构建 snapshotsByChapter",
            "skills": {},
            "issues": [{
                "severity": "critical",
                "category": "continuity",
                "ruleId": "R-LONGFORM-SNAPSHOT-01",
                "message": "长篇审计需要每章快照，但 events.jsonl 无法按章截断重放。",
                "location": {"type": "global", "ref": "state/events.jsonl"},
            }],
        }

    pair = ordered[-2:] if len(ordered) >= 2 else ordered
    if mode in ("incremental", "window"):
        off_chapters = pair
    else:
        off_chapters = ordered

    skills: dict[str, Any] = {
        "offscreen": detect_offscreen_gaps(
            chapters=off_chapters,
            snapshots_by_chapter=snapshots,
            events=events,
        ),
        "chronology": check_longform_chronology(chapters=off_chapters, events=events),
        "subplot": check_subplot_interleaving(chapters=ordered, outline=outline),
        "arc": compute_arc_progress(
            chapters=ordered,
            characters=characters,
            events=events,
            snapshots_by_chapter=snapshots,
        ),
    }

    last_id = ordered[-1]["id"] if ordered else ""
    snap_for_death = (
        current_snapshot
        if mode == "incremental" and current_snapshot
        else snapshots.get(last_id, current_snapshot or {})
    )
    scenes = build_scene_index(
        project_root, ordered,
        up_to_chapter_id=target_chapter_id if mode == "incremental" else None,
    )
    skills["death"] = check_death_permanence(
        snapshot=snap_for_death,
        scenes=scenes,
        events=events,
        only_chapter_id=target_chapter_id if mode == "incremental" else None,
    )

    if mode == "final":
        skills["travel"] = check_location_travel(
            events=events, scenes=scenes, world_setting=world_setting,
        )
        skills["decay"] = compute_relationship_decay(
            relationships=relationships,
            events=events,
            chapters=ordered,
            snapshots_by_chapter=snapshots,
            length_category=length_category,
        )
        texts = load_chapter_texts(project_root, ordered)
        skills["drip"] = detect_worldbuilding_drip(
            chapters=ordered,
            events=events,
            world_setting=world_setting,
            chapter_texts=texts,
            length_category=length_category,
        )
        wc = chapter_word_counts(project_root, ordered)
        skills["length_balance"] = check_chapter_length_balance(
            chapters=ordered, word_counts=wc, tolerance=0.4,
        )
    else:
        # incremental / window：窗口内章长均衡 + 末章 drip + 旅行
        wc = chapter_word_counts(project_root, ordered)
        skills["length_balance"] = check_chapter_length_balance(
            chapters=ordered, word_counts=wc, tolerance=0.4,
        )
        texts = load_chapter_texts(project_root, ordered)
        tail_id = target_chapter_id or (ordered[-1]["id"] if ordered else "")
        skills["drip"] = detect_worldbuilding_drip(
            chapters=[c for c in ordered if c.get("id") == tail_id] or ordered[-1:],
            events=events,
            world_setting=world_setting,
            chapter_texts=texts,
            length_category=length_category,
        )
        if mode == "window" and len(ordered) >= 2:
            window_ids = {c.get("id") for c in ordered}
            skills["travel"] = check_location_travel(
                events=events,
                scenes=[s for s in scenes if s.get("chapterId") in window_ids],
                world_setting=world_setting,
            )
            skills["decay"] = compute_relationship_decay(
                relationships=relationships,
                events=events,
                chapters=ordered,
                snapshots_by_chapter=snapshots,
                length_category=length_category,
            )
        elif mode == "incremental" and len(ordered) >= 2:
            skills["travel"] = check_location_travel(
                events=events,
                scenes=[s for s in scenes if s.get("chapterId") == target_chapter_id],
                world_setting=world_setting,
            )

    return {
        "enabled": True,
        "skipped": False,
        "mode": mode,
        "targetChapterId": target_chapter_id,
        "windowSize": window_size if mode == "window" else None,
        "windowChapterIds": [c.get("id") for c in ordered] if mode == "window" else None,
        "lengthCategory": length_category,
        "snapshotsBuilt": len(snapshots),
        "missingSnapshots": missing,
        "skills": skills,
    }


def detect_offscreen_gaps(
    *,
    chapters: list[dict[str, Any]],
    snapshots_by_chapter: dict[str, dict[str, Any]],
    events: list[dict[str, Any]],
) -> dict[str, Any]:
    """R-OFFSCREEN-EVENTS-01：相邻章快照显著 diff 需事件支撑。"""
    issues: list[dict[str, Any]] = []
    ordered = sorted(chapters, key=lambda c: int(c.get("index") or 0))
    if len(ordered) < 2:
        return {"score": 1.0, "issues": [], "stats": {"pairs": 0}}

    sorted_events = sorted(events, key=lambda e: int(e.get("realIndex", 0)))
    last_idx = _chapter_last_event_indices(sorted_events, ordered)
    gaps_checked = 0

    for i in range(len(ordered) - 1):
        ch_n, ch_next = ordered[i], ordered[i + 1]
        snap_before = snapshots_by_chapter.get(ch_n["id"]) or {}
        snap_after = snapshots_by_chapter.get(ch_next["id"]) or {}
        deltas = _character_snapshot_deltas(snap_before, snap_after)
        if not deltas:
            continue
        gaps_checked += 1
        between = _events_between_indices(
            sorted_events,
            last_idx.get(ch_n["id"], -1),
            last_idx.get(ch_next["id"], len(sorted_events) - 1),
        )
        notes = str(ch_next.get("notes") or "")
        if "acceptableImplicitDelta=true" in notes:
            continue

        for delta in deltas:
            if _event_supports_delta(between, delta):
                continue
            issues.append({
                "severity": "critical",
                "category": "continuity",
                "ruleId": "R-OFFSCREEN-EVENTS-01",
                "message": (
                    f"章节 `{ch_n['id']}` → `{ch_next['id']}` 之间角色 `{delta['characterId']}` "
                    f"的 `{delta['field']}` 从 `{delta['before']}` 变为 `{delta['after']}`，"
                    f"但缺少 offscreen_event / time_skip 等支撑事件。"
                ),
                "location": {
                    "type": "chapter",
                    "ref": f"{ch_n['id']}→{ch_next['id']}",
                },
                "suggestion": "在两章之间追加 offscreen_event 或对应 kind 的元数据事件。",
                "context": {
                    "before": delta.get("before"),
                    "after": delta.get("after"),
                    "supportingEventKinds": sorted(OFFSCREEN_EVENT_KINDS),
                },
            })

    score = _score_from_issues(issues, critical_penalty=0.35, must_penalty=0.15)
    return {
        "score": score,
        "issues": issues,
        "stats": {"pairsChecked": gaps_checked, "deltaIssues": len(issues)},
    }


def check_longform_chronology(
    *,
    chapters: list[dict[str, Any]],
    events: list[dict[str, Any]],
) -> dict[str, Any]:
    """R-LONGFORM-CHRONOLOGY-01：跨章时间跳跃需 time_skip 且 from/to 对齐。"""
    issues: list[dict[str, Any]] = []
    ordered = sorted(chapters, key=lambda c: int(c.get("index") or 0))

    for i in range(len(ordered) - 1):
        ch_n, ch_next = ordered[i], ordered[i + 1]
        if _chapter_is_flashback(ch_next):
            continue
        end_t = (ch_n.get("storyTimeEnd") or ch_n.get("storyTime") or "INIT").strip()
        start_t = (ch_next.get("storyTimeStart") or ch_next.get("storyTime") or "INIT").strip()
        if end_t == start_t:
            continue
        if not _has_time_skip_bridge(events, end_t, start_t, ch_n["id"], ch_next["id"]):
            issues.append({
                "severity": "critical",
                "category": "time",
                "ruleId": "R-LONGFORM-CHRONOLOGY-01",
                "message": (
                    f"章节 `{ch_n['id']}` 结束时间 `{end_t}` 与 `{ch_next['id']}` 开始时间 `{start_t}` "
                    f"不一致，但未找到对齐边界的 time_skip 事件。"
                ),
                "location": {"type": "chapter", "ref": f"{ch_n['id']}→{ch_next['id']}"},
                "suggestion": "追加 time_skip，from/to 严格等于两章 storyTimeEnd / storyTimeStart。",
            })

    for ev in events:
        if ev.get("kind") != "time_skip":
            continue
        payload = _time_skip_endpoints(ev)
        if not payload:
            continue
        frm, to = payload
        matched = False
        for i in range(len(ordered) - 1):
            a, b = ordered[i], ordered[i + 1]
            end_t = (a.get("storyTimeEnd") or a.get("storyTime") or "INIT").strip()
            start_t = (b.get("storyTimeStart") or b.get("storyTime") or "INIT").strip()
            if frm == end_t and to == start_t:
                matched = True
                break
        if not matched:
            issues.append({
                "severity": "must",
                "category": "time",
                "ruleId": "R-LONGFORM-CHRONOLOGY-01",
                "message": (
                    f"time_skip 事件 `{ev.get('id', '')}` 的 from=`{frm}` / to=`{to}` "
                    f"未与任何相邻章节边界对齐。"
                ),
                "location": {"type": "global", "ref": f"events:{ev.get('id', '')}"},
            })

    score = _score_from_issues(issues, critical_penalty=0.4, must_penalty=0.1)
    return {"score": score, "issues": issues, "stats": {"chapterPairs": max(0, len(ordered) - 1)}}


def check_subplot_interleaving(
    *,
    chapters: list[dict[str, Any]],
    outline: dict[str, Any],
) -> dict[str, Any]:
    """S-SUBPLOT-INTERLEAVING-01：副线推进节奏。"""
    issues: list[dict[str, Any]] = []
    subplots = outline.get("subplots") or []
    if not subplots:
        return {
            "score": 1.0,
            "issues": [{
                "severity": "info",
                "category": "structure",
                "ruleId": "S-SUBPLOT-INTERLEAVING-01",
                "message": "outline.subplots 为空，副线交织规则跳过。",
                "location": {"type": "global", "ref": "outline.subplots"},
            }],
            "stats": {"subplotCount": 0},
        }

    ordered = sorted(chapters, key=lambda c: int(c.get("index") or 0))
    n_ch = len(ordered)
    has_tracking = any(c.get("subplotsTouched") for c in ordered)
    if not has_tracking:
        return {
            "score": 0.75,
            "issues": [{
                "severity": "info",
                "category": "structure",
                "ruleId": "S-SUBPLOT-INTERLEAVING-01",
                "message": "章节未填写 subplotsTouched，副线交织规则降级。",
                "location": {"type": "global", "ref": "chapters.subplotsTouched"},
            }],
            "stats": {"degraded": True},
        }

    per_sub: list[dict[str, Any]] = []
    for sub in subplots:
        sid = sub.get("id") or ""
        if not sid:
            continue
        touched = [
            int(c.get("index") or 0)
            for c in ordered
            if sid in (c.get("subplotsTouched") or [])
        ]
        priority = (sub.get("priority") or "B").upper()
        should_gap, must_gap = SUBPLOT_GAP_THRESHOLDS.get(priority, SUBPLOT_GAP_THRESHOLDS["B"])

        if not touched:
            issues.append({
                "severity": "must",
                "category": "structure",
                "ruleId": "S-SUBPLOT-INTERLEAVING-01",
                "message": f"副线 `{sid}` 全篇未在 subplotsTouched 中出现。",
                "location": {"type": "global", "ref": f"outline.subplots[{sid}]"},
            })
            per_sub.append({"subplotId": sid, "maxGap": n_ch, "touched": []})
            continue

        extended = [0] + touched + [n_ch + 1]
        max_gap = max(b - a - 1 for a, b in zip(extended, extended[1:]))
        coverage = len(touched) / n_ch if n_ch else 0.0
        per_sub.append({
            "subplotId": sid, "maxGap": max_gap, "coverage": round(coverage, 3), "touched": touched,
        })

        if max_gap >= must_gap:
            issues.append({
                "severity": "must",
                "category": "pacing",
                "ruleId": "S-SUBPLOT-INTERLEAVING-01",
                "message": f"副线 `{sid}` 连续 {max_gap} 章未推进（priority={priority}，阈值 must={must_gap}）。",
                "location": {"type": "global", "ref": f"outline.subplots[{sid}]"},
                "context": {"maxGap": max_gap, "touchedIndices": touched},
            })
        elif max_gap >= should_gap:
            issues.append({
                "severity": "should",
                "category": "pacing",
                "ruleId": "S-SUBPLOT-INTERLEAVING-01",
                "message": f"副线 `{sid}` 连续 {max_gap} 章未推进（priority={priority}，阈值 should={should_gap}）。",
                "location": {"type": "global", "ref": f"outline.subplots[{sid}]"},
            })

        span = sub.get("expectedChapterSpan")
        if isinstance(span, (list, tuple)) and len(span) >= 2:
            lo, hi = int(span[0]), int(span[1])
            if min(touched) < lo:
                issues.append({
                    "severity": "should",
                    "category": "structure",
                    "ruleId": "S-SUBPLOT-INTERLEAVING-01",
                    "message": f"副线 `{sid}` 在第 {min(touched)} 章即激活，早于预期起点 {lo}。",
                    "location": {"type": "global", "ref": f"outline.subplots[{sid}]"},
                })
            if max(touched) > hi:
                issues.append({
                    "severity": "must",
                    "category": "structure",
                    "ruleId": "S-SUBPLOT-INTERLEAVING-01",
                    "message": f"副线 `{sid}` 在第 {max(touched)} 章仍推进，超出预期结束 {hi}。",
                    "location": {"type": "global", "ref": f"outline.subplots[{sid}]"},
                })
        if coverage > 0.7:
            issues.append({
                "severity": "should",
                "category": "pacing",
                "ruleId": "S-SUBPLOT-INTERLEAVING-01",
                "message": f"副线 `{sid}` 覆盖率 {coverage:.0%} > 70%，可能喧宾夺主。",
                "location": {"type": "global", "ref": f"outline.subplots[{sid}]"},
            })

    score = _score_from_issues(issues, critical_penalty=0.35, must_penalty=0.12)
    return {"score": score, "issues": issues, "stats": {"perSubplot": per_sub}}


def compute_arc_progress(
    *,
    chapters: list[dict[str, Any]],
    characters: list[dict[str, Any]],
    events: list[dict[str, Any]],
    snapshots_by_chapter: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """S-CHAPTER-ARC-PROGRESS-01：主要角色最长停滞段。"""
    issues: list[dict[str, Any]] = []
    ordered = sorted(chapters, key=lambda c: int(c.get("index") or 0))
    n_ch = len(ordered)
    if n_ch < 2:
        return {"score": 1.0, "issues": [], "stats": {}}

    tracked: list[dict[str, Any]] = []
    for c in characters:
        cid = c.get("id")
        if not cid:
            continue
        core = c.get("core") or {}
        role = core.get("roleInStory") or c.get("role") or ""
        if role not in ROLE_STAGNATION_THRESHOLDS:
            continue
        threshold = ROLE_STAGNATION_THRESHOLDS[role]
        progress_indices: list[int] = []
        for pos, ch in enumerate(ordered):
            notes = str(ch.get("notes") or "")
            if "quietChapter=true" in notes:
                continue
            idx = int(ch.get("index") or (pos + 1))
            if _chapter_has_arc_progress(
                cid, ch, pos, ordered, events, snapshots_by_chapter,
            ):
                progress_indices.append(idx)

        extended = [0] + progress_indices + [n_ch + 1]
        longest = max(b - a - 1 for a, b in zip(extended, extended[1:]))
        tracked.append({
            "characterId": cid,
            "role": role,
            "longestStagnation": longest,
            "threshold": threshold,
            "progressChapters": progress_indices,
        })
        if longest >= threshold * 2:
            sev = "must"
        elif longest >= threshold:
            sev = "should"
        else:
            continue
        issues.append({
            "severity": sev,
            "category": "character_voice",
            "ruleId": "S-CHAPTER-ARC-PROGRESS-01",
            "message": (
                f"角色 `{cid}`（{role}）最长 {longest} 章无显著弧线推进"
                f"（阈值每 {threshold} 章至少 1 次）。"
            ),
            "location": {"type": "character", "ref": cid},
            "context": {"longestStagnation": longest, "progressChapters": progress_indices},
        })

    if not tracked:
        return {"score": 1.0, "issues": [], "stats": {"tracked": 0}}

    bad = sum(1 for t in tracked if t["longestStagnation"] >= t["threshold"])
    score = round((len(tracked) - bad) / len(tracked), 3)
    return {"score": score, "issues": issues, "stats": {"perCharacter": tracked}}


# ── helpers ────────────────────────────────────────────────


def _chapter_last_event_indices(
    events: list[dict[str, Any]],
    chapters: list[dict[str, Any]],
) -> dict[str, int]:
    ids = {c["id"] for c in chapters if c.get("id")}
    last: dict[str, int] = {}
    for i, ev in enumerate(events):
        refs = ev.get("sourceRefs") or {}
        ch_id = refs.get("chapterId")
        if ch_id in ids:
            last[ch_id] = i
        for tag in ev.get("tags") or []:
            if isinstance(tag, str) and tag.startswith("chapter:"):
                cid = tag.split(":", 1)[1]
                if cid in ids:
                    last[cid] = i
    return last


def _events_between_indices(
    events: list[dict[str, Any]],
    lo: int,
    hi: int,
) -> list[dict[str, Any]]:
    """(lo, hi] 区间内的事件（不含 lo，含 hi）。"""
    if hi < 0:
        return []
    start = lo + 1
    end = min(hi, len(events) - 1)
    if start > end:
        return []
    return events[start : end + 1]


def _character_snapshot_deltas(
    before: dict[str, Any],
    after: dict[str, Any],
) -> list[dict[str, Any]]:
    """检测角色 core / metrics 的显著跨章变化。"""
    deltas: list[dict[str, Any]] = []
    chars_b = before.get("characters") or {}
    chars_a = after.get("characters") or {}
    all_ids = set(chars_b) | set(chars_a)

    for cid in sorted(all_ids):
        b = chars_b.get(cid) if isinstance(chars_b.get(cid), dict) else {}
        a = chars_a.get(cid) if isinstance(chars_a.get(cid), dict) else {}
        b_core = b.get("core") if isinstance(b.get("core"), dict) else {}
        a_core = a.get("core") if isinstance(a.get("core"), dict) else {}

        for field in ("status", "occupation"):
            bv, av = b_core.get(field), a_core.get(field)
            if bv != av and (bv is not None or av is not None):
                deltas.append({
                    "characterId": cid,
                    "field": f"core.{field}",
                    "path": f"characters/{cid}/core/{field}",
                    "before": bv,
                    "after": av,
                })

        for field in ("wealthLevel", "socialStatus"):
            bv, av = _as_number(b_core.get(field)), _as_number(a_core.get(field))
            if bv is not None and av is not None and abs(av - bv) > 10:
                deltas.append({
                    "characterId": cid,
                    "field": f"core.{field}",
                    "path": f"characters/{cid}/core/{field}",
                    "before": bv,
                    "after": av,
                })

        emo_b = b_core.get("emotionalState") if isinstance(b_core.get("emotionalState"), dict) else {}
        emo_a = a_core.get("emotionalState") if isinstance(a_core.get("emotionalState"), dict) else {}
        for metric in ("stress", "energy"):
            bv, av = _as_number(emo_b.get(metric)), _as_number(emo_a.get(metric))
            if bv is not None and av is not None and abs(av - bv) > 0.3:
                deltas.append({
                    "characterId": cid,
                    "field": f"core.emotionalState.{metric}",
                    "path": f"characters/{cid}/core/emotionalState/{metric}",
                    "before": bv,
                    "after": av,
                })

    rel_b = before.get("relationships") or {}
    rel_a = after.get("relationships") or {}
    rel_ids = set(rel_b) | set(rel_a)
    for rid in rel_ids:
        mb = (rel_b.get(rid) or {}).get("metrics") if isinstance(rel_b.get(rid), dict) else {}
        ma = (rel_a.get(rid) or {}).get("metrics") if isinstance(rel_a.get(rid), dict) else {}
        if not isinstance(mb, dict):
            mb = {}
        if not isinstance(ma, dict):
            ma = {}
        for metric in ("trust", "affection", "dependency", "respect"):
            bv, av = _as_number(mb.get(metric)), _as_number(ma.get(metric))
            if bv is not None and av is not None and abs(av - bv) > 0.3:
                deltas.append({
                    "characterId": rid,
                    "field": f"relationships.{rid}.metrics.{metric}",
                    "path": f"relationships/{rid}/metrics/{metric}",
                    "before": bv,
                    "after": av,
                })

    return deltas


def _event_supports_delta(
    between_events: list[dict[str, Any]],
    delta: dict[str, Any],
) -> bool:
    path = delta.get("path") or ""
    cid = delta.get("characterId") or ""
    for ev in between_events:
        if ev.get("kind") not in OFFSCREEN_EVENT_KINDS:
            continue
        if cid and cid in (ev.get("participants") or []):
            return True
        for cons in ev.get("consequences") or []:
            cpath = cons.get("path") or ""
            if path and (cpath == path or path in cpath or cpath in path):
                return True
    return False


def _has_time_skip_bridge(
    events: list[dict[str, Any]],
    end_t: str,
    start_t: str,
    ch_from: str,
    ch_to: str,
) -> bool:
    for ev in events:
        if ev.get("kind") != "time_skip":
            continue
        payload = _time_skip_endpoints(ev)
        if not payload:
            continue
        frm, to = payload
        if frm == end_t and to == start_t:
            return True
        refs = ev.get("sourceRefs") or {}
        if refs.get("chapterId") in (ch_from, ch_to):
            return True
        tags = ev.get("tags") or []
        if any(t in (f"chapter:{ch_from}", f"chapter:{ch_to}") for t in tags):
            return True
    return False


def _time_skip_endpoints(ev: dict[str, Any]) -> tuple[str, str] | None:
    """从 consequences 或顶层字段解析 time_skip 的 from/to。"""
    for cons in ev.get("consequences") or []:
        val = cons.get("value")
        if isinstance(val, dict) and val.get("from") and val.get("to"):
            return str(val["from"]).strip(), str(val["to"]).strip()
    summary = ev.get("summary") or ""
    if "→" in summary:
        parts = summary.split("→", 1)
        if len(parts) == 2:
            return parts[0].strip()[:64], parts[1].strip()[:64]
    return None


def _chapter_is_flashback(chapter: dict[str, Any]) -> bool:
    notes = str(chapter.get("notes") or "")
    return "isFlashback=true" in notes or "flashback=true" in notes.lower()


def _chapter_has_arc_progress(
    character_id: str,
    chapter: dict[str, Any],
    chapter_index: int,
    ordered: list[dict[str, Any]],
    events: list[dict[str, Any]],
    snapshots_by_chapter: dict[str, dict[str, Any]],
) -> bool:
    ch_id = chapter.get("id") or ""
    for ev in events:
        if ev.get("kind") not in ARC_PROGRESS_EVENT_KINDS:
            continue
        refs = ev.get("sourceRefs") or {}
        if refs.get("chapterId") != ch_id:
            tags = ev.get("tags") or []
            if f"chapter:{ch_id}" not in tags:
                continue
        refs_c = refs.get("characterId") or refs.get("targetCharacterId")
        if refs_c == character_id:
            return True
        if character_id in (ev.get("participants") or []):
            return True
        for cons in ev.get("consequences") or []:
            path = cons.get("path") or ""
            if f"characters/{character_id}/" in path:
                return True

    if chapter_index <= 0:
        return False
    prev = ordered[chapter_index - 1]
    if not prev:
        return False
    snap_b = snapshots_by_chapter.get(prev.get("id") or "")
    snap_a = snapshots_by_chapter.get(ch_id)
    if not snap_b or not snap_a:
        return False
    for delta in _character_snapshot_deltas(snap_b, snap_a):
        if delta.get("characterId") == character_id:
            if "emotionalState" in delta.get("field", ""):
                return True
            if delta.get("field", "").startswith("core.wealth") or delta.get("field", "").startswith("core.social"):
                return True
    return False


def _as_number(val: Any) -> float | None:
    if isinstance(val, (int, float)):
        return float(val)
    return None


def _score_from_issues(
    issues: list[dict[str, Any]],
    *,
    critical_penalty: float,
    must_penalty: float,
) -> float:
    crit = sum(1 for i in issues if i.get("severity") == "critical")
    must = sum(1 for i in issues if i.get("severity") == "must")
    if crit > 0:
        return max(0.0, round(0.5 - must_penalty * must - 0.1 * (crit - 1), 3))
    return max(0.0, round(1.0 - must_penalty * must - 0.05 * sum(
        1 for i in issues if i.get("severity") == "should"
    ), 3))


def collect_longform_issues(pack: dict[str, Any]) -> list[dict[str, Any]]:
    """从 run_longform_final_audit 结果提取全部 issues（含顶层 critical）。"""
    out: list[dict[str, Any]] = []
    for iss in pack.get("issues") or []:
        out.append(dict(iss))
    skip_keys = {"llm_supplement"}
    for name, res in (pack.get("skills") or {}).items():
        if name in skip_keys or not isinstance(res, dict):
            continue
        for iss in res.get("issues") or []:
            if iss.get("severity") == "info":
                continue
            out.append(dict(iss))
    return _dedupe_issues(out)


def _dedupe_issues(issues: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, str, str]] = set()
    out: list[dict[str, Any]] = []
    for iss in issues:
        key = (
            iss.get("ruleId") or "",
            iss.get("severity") or "",
            (iss.get("location") or {}).get("ref") or "",
        )
        if key in seen:
            continue
        seen.add(key)
        out.append(iss)
    return out
