# 该文件由 Cursor 自动生成
"""长篇一致性 skill 扩展（travel / decay / drip / 章长均衡 / 死亡不可逆）。"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .longform import _score_from_issues, is_longform_length


def resolve_length_category(
    project_root: Path,
    project_raw: dict[str, Any] | None = None,
) -> str:
    """project.json.lengthCategory 优先，否则 bible/story-brief.json。"""
    if project_raw and project_raw.get("lengthCategory"):
        return str(project_raw["lengthCategory"])
    brief_path = project_root / "bible" / "story-brief.json"
    if brief_path.exists():
        try:
            brief = json.loads(brief_path.read_text(encoding="utf-8"))
            if brief.get("lengthCategory"):
                return str(brief["lengthCategory"])
        except (OSError, json.JSONDecodeError):
            pass
    if project_raw:
        return str(project_raw.get("lengthCategory", "short"))
    return "short"


def build_scene_index(
    project_root: Path,
    chapters: list[dict[str, Any]],
    *,
    up_to_chapter_id: str | None = None,
) -> list[dict[str, Any]]:
    """从 drafts/<ch>/scene-*.json 构建场景索引。"""
    ordered = sorted(chapters, key=lambda c: int(c.get("index") or 0))
    if up_to_chapter_id:
        cut = []
        for ch in ordered:
            cut.append(ch)
            if ch.get("id") == up_to_chapter_id:
                break
        ordered = cut

    scenes: list[dict[str, Any]] = []
    for ch in ordered:
        cid = ch.get("id") or ""
        drafts = project_root / "drafts" / cid
        if not drafts.is_dir():
            continue
        for f in sorted(drafts.glob("scene-*.json")):
            try:
                scene = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            loc = scene.get("location") or {}
            loc_id = loc.get("id") if isinstance(loc, dict) else loc
            scenes.append({
                "sceneId": scene.get("id", f.stem),
                "beatId": scene.get("beatId"),
                "chapterId": cid,
                "storyTime": scene.get("storyTime") or ch.get("storyTimeStart") or "INIT",
                "location": str(loc_id) if loc_id else "",
                "participantIds": list(scene.get("participants") or scene.get("participantIds") or []),
            })
    return scenes


def chapter_word_counts(
    project_root: Path,
    chapters: list[dict[str, Any]],
) -> dict[str, int]:
    """每章字数：优先 Chapter.actualWordCount / wordCount，否则累加 scene wordCount。"""
    counts: dict[str, int] = {}
    for ch in chapters:
        cid = ch.get("id") or ""
        if not cid:
            continue
        direct = ch.get("actualWordCount") or ch.get("wordCount")
        if isinstance(direct, int) and direct > 0:
            counts[cid] = direct
            continue
        total = 0
        drafts = project_root / "drafts" / cid
        if drafts.is_dir():
            for f in drafts.glob("scene-*.json"):
                try:
                    scene = json.loads(f.read_text(encoding="utf-8"))
                    total += int(scene.get("wordCount") or 0)
                except (OSError, json.JSONDecodeError, TypeError, ValueError):
                    continue
        counts[cid] = total
    return counts


def load_chapter_texts(
    project_root: Path,
    chapters: list[dict[str, Any]],
) -> dict[str, str]:
    """合并 manuscript 或 drafts 正文，供 drip 启发式检测。"""
    texts: dict[str, str] = {}
    for ch in chapters:
        cid = ch.get("id") or ""
        if not cid:
            continue
        ms = project_root / "manuscript" / f"{cid}.md"
        if ms.exists():
            texts[cid] = ms.read_text(encoding="utf-8")
            continue
        parts: list[str] = []
        drafts = project_root / "drafts" / cid
        if drafts.is_dir():
            for f in sorted(drafts.glob("scene-*.draft.md")):
                try:
                    parts.append(f.read_text(encoding="utf-8"))
                except OSError:
                    continue
        texts[cid] = "\n\n".join(parts)
    return texts


def check_location_travel(
    *,
    events: list[dict[str, Any]],
    scenes: list[dict[str, Any]],
    world_setting: dict[str, Any],
) -> dict[str, Any]:
    """R-LOCATION-TRAVEL-01：跨场景换地点需 location_travel 事件支撑。"""
    issues: list[dict[str, Any]] = []
    places = world_setting.get("places") or []
    has_connections = any(
        isinstance(p, dict) and (p.get("connections") or [])
        for p in places
    )
    if not scenes:
        return {"score": 1.0, "issues": [], "stats": {"scenePairs": 0}}

    if not has_connections:
        return {
            "score": 0.75,
            "issues": [{
                "severity": "info",
                "category": "continuity",
                "ruleId": "R-LOCATION-TRAVEL-01",
                "message": "world.places 未声明 connections，旅行时长规则降级。",
                "location": {"type": "global", "ref": "bible/world.json"},
            }],
            "stats": {"degraded": True},
        }

    travel_events = [e for e in events if e.get("kind") == "location_travel"]
    checked = 0
    for i in range(len(scenes) - 1):
        s_prev, s_curr = scenes[i], scenes[i + 1]
        loc_a, loc_b = s_prev.get("location"), s_curr.get("location")
        if not loc_a or not loc_b or loc_a == loc_b:
            continue
        checked += 1
        if _has_location_travel_between(
            travel_events, loc_a, loc_b,
            s_prev.get("chapterId"), s_curr.get("chapterId"),
        ):
            continue
        issues.append({
            "severity": "must",
            "category": "continuity",
            "ruleId": "R-LOCATION-TRAVEL-01",
            "message": (
                f"场景 `{s_prev.get('sceneId')}`（{loc_a}）→ `{s_curr.get('sceneId')}`（{loc_b}）"
                f" 换地点但未找到 location_travel 事件。"
            ),
            "location": {
                "type": "scene",
                "ref": f"{s_prev.get('sceneId')}→{s_curr.get('sceneId')}",
            },
            "suggestion": "在 events.jsonl 追加 location_travel，duration 对齐 world.connections。",
        })

    score = _score_from_issues(issues, critical_penalty=0.4, must_penalty=0.12)
    return {"score": score, "issues": issues, "stats": {"scenePairs": checked}}


def compute_relationship_decay(
    *,
    relationships: list[dict[str, Any]],
    events: list[dict[str, Any]],
    chapters: list[dict[str, Any]],
    snapshots_by_chapter: dict[str, dict[str, Any]],
    length_category: str,
) -> dict[str, Any]:
    """S-RELATIONSHIP-DECAY-01：长间隔无互动关系应衰减。"""
    if not is_longform_length(length_category) or len(chapters) < 5:
        return {
            "score": 1.0,
            "issues": [{
                "severity": "info",
                "category": "relationship",
                "ruleId": "S-RELATIONSHIP-DECAY-01",
                "message": "章节数 < 5 或短篇，关系衰减规则跳过。",
                "location": {"type": "global", "ref": "chapters"},
            }],
            "stats": {"skipped": True},
        }

    ordered = sorted(chapters, key=lambda c: int(c.get("index") or 0))
    current = ordered[-1]
    current_snap = snapshots_by_chapter.get(current["id"]) or {}
    issues: list[dict[str, Any]] = []
    per_rel: list[dict[str, Any]] = []

    for rel in relationships:
        rid = rel.get("id") or ""
        if not rid:
            continue
        if (rel.get("metadata") or {}).get("frozen") is True:
            continue
        last_ch = _last_interaction_chapter(rid, events, ordered)
        gap = (
            int(current.get("index") or len(ordered))
            - int(last_ch.get("index") or 0)
            if last_ch
            else len(ordered)
        )
        if gap < 5:
            continue

        snap_last = snapshots_by_chapter.get(last_ch["id"]) if last_ch else {}
        expected = {m: gap * rate for m, rate in (
            ("intimacy", 0.02), ("dependency", 0.02), ("trust", 0.01), ("affection", 0.01),
        )}
        actual = _relationship_metric_delta(snap_last or {}, current_snap, rid)
        stale_metrics = [
            m for m, exp in expected.items()
            if abs(actual.get(m, 0.0)) < exp * 0.5
        ]
        per_rel.append({
            "relationshipId": rid,
            "gapChapters": gap,
            "lastChapterId": last_ch.get("id") if last_ch else None,
            "staleMetrics": stale_metrics,
        })
        if stale_metrics:
            issues.append({
                "severity": "should",
                "category": "relationship",
                "ruleId": "S-RELATIONSHIP-DECAY-01",
                "message": (
                    f"关系 `{rid}` 已连续 {gap} 章无互动，"
                    f"指标 {', '.join(stale_metrics)} 几乎未衰减（期望随间隔下降）。"
                ),
                "location": {"type": "global", "ref": f"relationships/{rid}"},
                "context": {"expectedDecay": expected, "actualDelta": actual},
            })

    score = _score_from_issues(issues, critical_penalty=0.35, must_penalty=0.1)
    return {"score": score, "issues": issues, "stats": {"perRelationship": per_rel}}


def detect_worldbuilding_drip(
    *,
    chapters: list[dict[str, Any]],
    events: list[dict[str, Any]],
    world_setting: dict[str, Any],
    chapter_texts: dict[str, str] | None = None,
    length_category: str = "novel",
) -> dict[str, Any]:
    """S-WORLDBUILDING-DRIP-01：程序化检测新角色密度 + 启发式设定铺陈段。"""
    if not is_longform_length(length_category):
        return {"score": 1.0, "issues": [], "stats": {"skipped": True}}

    issues: list[dict[str, Any]] = []
    per_ch: list[dict[str, Any]] = []
    intro_by_ch: dict[str, int] = {}
    for ev in events:
        if ev.get("kind") != "character_introduced":
            continue
        refs = ev.get("sourceRefs") or {}
        cid = refs.get("chapterId")
        if not cid:
            for tag in ev.get("tags") or []:
                if isinstance(tag, str) and tag.startswith("chapter:"):
                    cid = tag.split(":", 1)[1]
        if cid:
            intro_by_ch[cid] = intro_by_ch.get(cid, 0) + 1

    glossary = world_setting.get("glossary") or []
    places = world_setting.get("places") or []

    for ch in sorted(chapters, key=lambda c: int(c.get("index") or 0)):
        ch_id = ch.get("id") or ""
        new_chars = intro_by_ch.get(ch_id, 0)
        notes = str(ch.get("notes") or "")
        if "worldDumpAllowed=true" in notes and int(ch.get("index") or 0) == 1:
            per_ch.append({"chapterId": ch_id, "newCharacters": new_chars, "exempt": True})
            continue

        dump_len = 0
        if chapter_texts and ch_id in chapter_texts:
            dump_len = _longest_setting_dump_chars(chapter_texts[ch_id])

        per_ch.append({
            "chapterId": ch_id,
            "newCharacters": new_chars,
            "longestSettingDump": dump_len,
            "glossarySize": len(glossary),
            "placesSize": len(places),
        })

        if new_chars > 6:
            issues.append({
                "severity": "must",
                "category": "structure",
                "ruleId": "S-WORLDBUILDING-DRIP-01",
                "message": f"章节 `{ch_id}` 新登场角色 {new_chars} 个（>6）。",
                "location": {"type": "chapter", "ref": ch_id},
            })
        elif new_chars > 3:
            issues.append({
                "severity": "should",
                "category": "structure",
                "ruleId": "S-WORLDBUILDING-DRIP-01",
                "message": f"章节 `{ch_id}` 新登场角色 {new_chars} 个（>3）。",
                "location": {"type": "chapter", "ref": ch_id},
            })
        if dump_len >= 400:
            issues.append({
                "severity": "must",
                "category": "structure",
                "ruleId": "S-WORLDBUILDING-DRIP-01",
                "message": f"章节 `{ch_id}` 疑似连续设定铺陈约 {dump_len} 字（≥400）。",
                "location": {"type": "chapter", "ref": ch_id},
            })
        elif dump_len >= 200:
            issues.append({
                "severity": "should",
                "category": "structure",
                "ruleId": "S-WORLDBUILDING-DRIP-01",
                "message": f"章节 `{ch_id}` 疑似连续设定铺陈约 {dump_len} 字（≥200）。",
                "location": {"type": "chapter", "ref": ch_id},
            })

    if not glossary and not places:
        issues.append({
            "severity": "info",
            "category": "structure",
            "ruleId": "S-WORLDBUILDING-DRIP-01",
            "message": "world 无 glossary/places 登记，仅检测角色密度与设定铺陈启发式。",
            "location": {"type": "global", "ref": "bible/world.json"},
        })

    score = _score_from_issues(issues, critical_penalty=0.35, must_penalty=0.12)
    return {"score": score, "issues": issues, "stats": {"perChapter": per_ch}}


def check_chapter_length_balance(
    *,
    chapters: list[dict[str, Any]],
    word_counts: dict[str, int],
    tolerance: float = 0.4,
) -> dict[str, Any]:
    """S-CHAPTER-LENGTH-BALANCE-01：章节字数相对全篇均值偏离。"""
    issues: list[dict[str, Any]] = []
    vals = [word_counts.get(c.get("id") or "", 0) for c in chapters]
    positive = [v for v in vals if v > 0]
    if len(positive) < 2:
        return {"score": 1.0, "issues": [], "stats": {"avgWords": 0}}

    avg = sum(positive) / len(positive)
    per_ch: list[dict[str, Any]] = []
    for ch in chapters:
        cid = ch.get("id") or ""
        actual = word_counts.get(cid, 0)
        if actual <= 0:
            continue
        ratio = actual / avg if avg else 1.0
        deviation = abs(ratio - 1.0)
        notes = str(ch.get("notes") or "")
        exempt = any(
            x in notes
            for x in ("lengthExceptionReason=\"climax\"", "lengthExceptionReason=\"finale\"",
                      "lengthExceptionReason=\"transition\"")
        )
        per_ch.append({
            "chapterId": cid, "actualWords": actual, "avgWords": round(avg),
            "deviation": round(deviation, 3),
        })
        if exempt:
            continue
        if deviation > 0.7:
            issues.append({
                "severity": "must",
                "category": "pacing",
                "ruleId": "S-CHAPTER-LENGTH-BALANCE-01",
                "message": (
                    f"章节 `{cid}` 字数 {actual} 偏离全篇均值 {avg:.0f} 达 {deviation:.0%}（>70%）。"
                ),
                "location": {"type": "chapter", "ref": cid},
            })
        elif deviation > tolerance:
            issues.append({
                "severity": "should",
                "category": "pacing",
                "ruleId": "S-CHAPTER-LENGTH-BALANCE-01",
                "message": (
                    f"章节 `{cid}` 字数 {actual} 偏离全篇均值 {avg:.0f} 达 {deviation:.0%}（>{tolerance:.0%}）。"
                ),
                "location": {"type": "chapter", "ref": cid},
            })

    score = _score_from_issues(issues, critical_penalty=0.35, must_penalty=0.12)
    return {
        "score": score,
        "issues": issues,
        "stats": {"avgWords": round(avg), "perChapter": per_ch},
    }


def check_death_permanence(
    *,
    snapshot: dict[str, Any],
    scenes: list[dict[str, Any]],
    events: list[dict[str, Any]],
    only_chapter_id: str | None = None,
) -> dict[str, Any]:
    """R-DEATH-PERMANENCE-01：已死亡角色不得再登场。"""
    issues: list[dict[str, Any]] = []
    chars = snapshot.get("characters") or {}
    dead_ids = {
        cid for cid, body in chars.items()
        if isinstance(body, dict)
        and (body.get("core") or {}).get("status") == "dead"
    }
    if not dead_ids:
        return {"score": 1.0, "issues": [], "stats": {"deadCount": 0}}

    checked_scenes = [
        s for s in scenes
        if not only_chapter_id or s.get("chapterId") == only_chapter_id
    ]
    violations: list[str] = []
    for scene in checked_scenes:
        for pid in scene.get("participantIds") or []:
            if pid in dead_ids:
                violations.append(
                    f"{scene.get('sceneId')} 含已死亡角色 {pid}"
                )

    for ev in events:
        if only_chapter_id:
            refs = ev.get("sourceRefs") or {}
            if refs.get("chapterId") != only_chapter_id:
                tags = ev.get("tags") or []
                if f"chapter:{only_chapter_id}" not in tags:
                    continue
        kind = ev.get("kind") or ""
        if kind not in {
            "relationship_label_change", "goal_status_change",
            "knowledge_acquired", "secret_revealed",
        }:
            continue
        target = (ev.get("sourceRefs") or {}).get("characterId") or (
            (ev.get("sourceRefs") or {}).get("targetCharacterId")
        )
        if target in dead_ids:
            violations.append(f"事件 {ev.get('id', '')} 针对已死亡角色 {target}")

    for v in violations:
        issues.append({
            "severity": "critical",
            "category": "presence",
            "ruleId": "R-DEATH-PERMANENCE-01",
            "message": f"死亡不可逆违规：{v}。",
            "location": {
                "type": "chapter" if only_chapter_id else "global",
                "ref": only_chapter_id or "events",
            },
        })

    score = 1.0 if not issues else 0.0
    return {
        "score": score,
        "issues": issues,
        "stats": {"deadCount": len(dead_ids), "violations": len(violations)},
    }


# ── helpers ────────────────────────────────────────────────


def _has_location_travel_between(
    travel_events: list[dict[str, Any]],
    loc_a: str,
    loc_b: str,
    ch_a: str | None,
    ch_b: str | None,
) -> bool:
    for ev in travel_events:
        payload = ev.get("consequences") or []
        for cons in payload:
            val = cons.get("value")
            if isinstance(val, dict):
                frm, to = val.get("from"), val.get("to")
                if {str(frm), str(to)} == {loc_a, loc_b}:
                    return True
        summary = ev.get("summary") or ""
        if loc_a in summary and loc_b in summary:
            return True
        refs = ev.get("sourceRefs") or {}
        if ch_a and ch_b and refs.get("chapterId") in (ch_a, ch_b):
            return True
    return False


def _last_interaction_chapter(
    rel_id: str,
    events: list[dict[str, Any]],
    ordered: list[dict[str, Any]],
) -> dict[str, Any] | None:
    ch_by_id = {c["id"]: c for c in ordered if c.get("id")}
    last: dict[str, Any] | None = None
    for ev in sorted(events, key=lambda e: int(e.get("realIndex", 0))):
        if _event_touches_relationship(ev, rel_id):
            refs = ev.get("sourceRefs") or {}
            cid = refs.get("chapterId")
            if not cid:
                for tag in ev.get("tags") or []:
                    if isinstance(tag, str) and tag.startswith("chapter:"):
                        cid = tag.split(":", 1)[1]
            if cid and cid in ch_by_id:
                last = ch_by_id[cid]
    return last


def _event_touches_relationship(ev: dict[str, Any], rel_id: str) -> bool:
    if ev.get("kind") == "scene_confirmed":
        parts = ev.get("participants") or []
        if len(parts) >= 2:
            return True
    if ev.get("kind") in {"relationship_label_change", "offscreen_event"}:
        refs = ev.get("sourceRefs") or {}
        if refs.get("relationshipId") == rel_id:
            return True
    for cons in ev.get("consequences") or []:
        path = cons.get("path") or ""
        if f"relationships/{rel_id}" in path:
            return True
    return False


def _relationship_metric_delta(
    snap_a: dict[str, Any],
    snap_b: dict[str, Any],
    rel_id: str,
) -> dict[str, float]:
    rels_a = snap_a.get("relationships") or {}
    rels_b = snap_b.get("relationships") or {}
    ma = (rels_a.get(rel_id) or {}).get("metrics") if isinstance(rels_a.get(rel_id), dict) else {}
    mb = (rels_b.get(rel_id) or {}).get("metrics") if isinstance(rels_b.get(rel_id), dict) else {}
    if not isinstance(ma, dict):
        ma = {}
    if not isinstance(mb, dict):
        mb = {}
    out: dict[str, float] = {}
    for key in ("trust", "affection", "dependency", "intimacy", "respect"):
        va, vb = ma.get(key), mb.get(key)
        if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
            out[key] = float(vb) - float(va)
    return out


def _longest_setting_dump_chars(text: str) -> int:
    """无对白标记的连续段落最大字数（启发式）。"""
    if not text:
        return 0
    paras = re.split(r"\n\s*\n", text)
    longest = 0
    dialogue_markers = ("「", "」", "“", "”", "说", "问", "答", "喊", "低声")
    for para in paras:
        p = para.strip()
        if len(p) < 80:
            continue
        if any(m in p for m in dialogue_markers):
            continue
        longest = max(longest, len(p))
    return longest
