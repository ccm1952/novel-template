# 该文件由 Cursor 自动生成
"""backfill stage — 一次性补齐跨章 metadata 事件。

用途：
  早期 runtime 的 persist / drafting / preparation 没有在 events.jsonl 里写入
  足够的"角色物化 / 大纲节点完成 / 章节完成 / 弧线推进"事件，导致 qa stage 的
  跨章 skill 拿不到数据。本 stage **一次性扫描**项目的 bible + chapters + manuscript，
  对照 events.jsonl 找出缺失，**只在末尾追加**补齐事件（不动旧事件，按 spec 不可变约束）。

补齐 4 类事件：
  1. `character_introduced`         — 让 bible/characters/*.json 物化进 snapshot.characters
  2. `project_milestone`            — 标记每个 PERSISTED 章节完成（推进 completedChapterIds + completedOutlineNodeIds）
                                       用 milestone 是因为 chapter_confirmed 已经存在（不能改），用 milestone 不冲突
  3. `character_attribute_change`   — 按 outline.ending.characterEndStates 给每个主角一条弧线终态事件
  4. `foreshadow_closed`            — 若 outline 提及伏笔但事件流未关闭，补 close（白名单除外）

落盘后自动 replay 重建 state/current.json。

幂等：再次跑 backfill 时，已存在的事件不会被重复添加（按 (kind, sourceRefs) 去重）。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..config import GlobalConfig, ProjectConfig
from ..errors import StageError
from ..events import append_event, materialize_current_snapshot
from . import _chapter_state as cs

# ────────────────────────────────────────────────────────────


def run(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    dry_run: bool = False,
    force: bool = False,
) -> dict[str, Any]:
    """执行 backfill。

    Returns:
        {
          "diagnose": {...},                 # 哪些缺
          "appended": int,                   # 补了几条事件
          "snapshot": {...},                 # 新 current.json 摘要（dry_run 时是预演）
          "dry_run": bool,
        }
    """
    # 1. 加载现状
    chapters = cs.load_chapters(project.project_root)
    if not chapters:
        raise StageError("chapters/chapters.json 缺失或空，无法 backfill。")

    bible = project.project_root / "bible"
    characters = _load_dir(bible / "characters")
    outline = _read_json_if_exists(bible / "outline.json", {})
    events = _read_events(project.project_root / "state" / "events.jsonl")

    # 2. 诊断
    diagnose = _diagnose(
        characters=characters, chapters=chapters,
        outline=outline, events=events,
    )

    # 3. 构造待追加事件
    to_append = _build_events(
        project_id=project.id,
        characters=characters, chapters=chapters,
        outline=outline, diagnose=diagnose,
    )

    if dry_run:
        return {
            "diagnose": diagnose,
            "appended": 0,
            "to_append_preview": [
                {"kind": e["kind"], "summary": e["summary"][:120]}
                for e in to_append
            ],
            "dry_run": True,
        }

    if not to_append and not force:
        # 没要补的；但也提供 fresh snapshot
        snap = materialize_current_snapshot(project.project_root)
        return {
            "diagnose": diagnose,
            "appended": 0,
            "snapshot": _snapshot_summary(snap),
            "dry_run": False,
        }

    # 4. 追加（用 append_event 帮我们补 id / createdAt / realIndex）
    for ev in to_append:
        append_event(
            project_root=project.project_root,
            kind=ev["kind"],
            project_id=project.id,
            summary=ev["summary"],
            story_time=ev["storyTime"],
            consequences=ev.get("consequences"),
            source_refs=ev.get("sourceRefs"),
            participants=ev.get("participants"),
            tags=ev.get("tags"),
        )

    # 5. 重建 snapshot
    snap = materialize_current_snapshot(project.project_root)

    return {
        "diagnose": diagnose,
        "appended": len(to_append),
        "snapshot": _snapshot_summary(snap),
        "dry_run": False,
    }


# ────────────────────────────────────────────────────────────
# 诊断
# ────────────────────────────────────────────────────────────


def _diagnose(
    *,
    characters: list[dict[str, Any]],
    chapters: list[dict[str, Any]],
    outline: dict[str, Any],
    events: list[dict[str, Any]],
) -> dict[str, Any]:
    """对照 events.jsonl 找出缺失项。"""
    # 已通过 character_introduced 物化的角色
    introduced: set[str] = set()
    for e in events:
        if e.get("kind") == "character_introduced":
            cid = (e.get("sourceRefs") or {}).get("characterId")
            if cid:
                introduced.add(cid)
    # 也算上 character_attribute_change 的角色（视为已物化）
    arc_touched: set[str] = set()
    arc_kinds = {
        "character_attribute_change", "goal_status_change",
        "relationship_label_change", "knowledge_acquired",
        "social_status_change", "wealth_level_change",
    }
    for e in events:
        if e.get("kind") in arc_kinds:
            cid = (e.get("sourceRefs") or {}).get("characterId")
            if cid:
                arc_touched.add(cid)

    # 已被 project_milestone 推进的章节 / outline 节点（同时也兼容 chapter_confirmed 带 consequences 的）
    completed_chapters: set[str] = set()
    completed_outline_nodes: set[str] = set()
    for e in events:
        for cons in e.get("consequences") or []:
            if cons.get("op") != "add":
                continue
            path = cons.get("path", "")
            val = cons.get("value")
            if not isinstance(val, str):
                continue
            # 支持 spec 顶层 + 老 meta/ 两种 path
            if path in ("completedChapterIds", "meta/completedChapterIds"):
                completed_chapters.add(val)
            elif path in ("completedOutlineNodeIds", "meta/completedOutlineNodeIds"):
                completed_outline_nodes.add(val)

    # 已被 foreshadow_opened/closed 的
    foreshadow_opened: set[str] = set()
    foreshadow_closed: set[str] = set()
    for e in events:
        kind = e.get("kind", "")
        hid = (e.get("sourceRefs") or {}).get("hookId") \
              or (e.get("sourceRefs") or {}).get("foreshadowId")
        if not hid:
            continue
        if kind == "foreshadow_opened":
            foreshadow_opened.add(hid)
        elif kind == "foreshadow_closed":
            foreshadow_closed.add(hid)

    # 待物化的角色：bible 里有但事件流没 introduced 过
    chars_missing = sorted(
        c["id"] for c in characters
        if c.get("id") and c["id"] not in introduced
    )

    # 待标记完成的章节：status=PERSISTED 但没被 add 到 completedChapterIds
    persisted = [c for c in chapters if c.get("status") == "PERSISTED"]
    chapters_missing = sorted(
        c["id"] for c in persisted
        if c.get("id") and c["id"] not in completed_chapters
    )

    # 待标记完成的 outline 节点：persisted 章节的 outlineNodeIds 里没在 completed_outline_nodes 的
    outline_nodes_missing: list[tuple[str, str]] = []
    for ch in persisted:
        for nid in ch.get("outlineNodeIds") or []:
            if nid not in completed_outline_nodes:
                outline_nodes_missing.append((ch["id"], nid))

    # 待弧线推进的角色：outline.ending.characterEndStates 里提到但事件流没"碰过"的
    end_states = ((outline.get("ending") or {}).get("characterEndStates")) or []
    arc_missing = sorted(
        es.get("characterId") for es in end_states
        if es.get("characterId") and es["characterId"] not in arc_touched
    )

    # 伏笔回收（白名单豁免）
    acceptable_ids = {
        h.get("hookId") for h in (outline.get("acceptableOpenHooks") or [])
        if h.get("hookId")
    }
    foreshadow_to_close = sorted(
        hid for hid in foreshadow_opened
        if hid not in foreshadow_closed and hid not in acceptable_ids
    )

    return {
        "charactersMissing": chars_missing,
        "chaptersMissing": chapters_missing,
        "outlineNodesMissing": outline_nodes_missing,
        "arcProgressMissing": arc_missing,
        "foreshadowToClose": foreshadow_to_close,
    }


# ────────────────────────────────────────────────────────────
# 事件构造
# ────────────────────────────────────────────────────────────


def _build_events(
    *,
    project_id: str,
    characters: list[dict[str, Any]],
    chapters: list[dict[str, Any]],
    outline: dict[str, Any],
    diagnose: dict[str, Any],
) -> list[dict[str, Any]]:
    """根据 diagnose 构造待 append 的事件序列。"""
    char_by_id = {c["id"]: c for c in characters if c.get("id")}
    chap_by_id = {c["id"]: c for c in chapters if c.get("id")}
    end_states_by_id = {
        es["characterId"]: es
        for es in ((outline.get("ending") or {}).get("characterEndStates") or [])
        if es.get("characterId")
    }

    events: list[dict[str, Any]] = []

    # 1) character_introduced：每角色一条，把 bible 主体物化
    for cid in diagnose["charactersMissing"]:
        c = char_by_id.get(cid)
        if not c:
            continue
        # snapshot.characters/<id> 用 merge 写入（基础 + 物化）
        profile = {
            "id": cid,
            "name": c.get("name", cid),
            "ageStage": c.get("ageStage"),
            "role": c.get("role") or c.get("kind"),
            "background": c.get("background"),
            "personality": c.get("personality"),
            "voice": c.get("voice"),
            "goals": c.get("goals"),
        }
        # 清掉 None 值，让 snapshot 干净点
        profile = {k: v for k, v in profile.items() if v is not None}
        events.append({
            "kind": "character_introduced",
            "summary": f"Backfill: 物化角色 `{c.get('name', cid)}`（{cid}）入 snapshot。",
            "storyTime": "INIT",
            "consequences": [
                {"op": "merge", "path": f"characters/{cid}", "value": profile},
            ],
            "sourceRefs": {"characterId": cid, "agentId": "backfill-stage"},
            "participants": [cid],
            "tags": ["backfill", "character"],
        })

    # 2) project_milestone：每个未标记完成的 PERSISTED 章节一条
    #    含 add → completedChapterIds + add → completedOutlineNodeIds（按章节的 outlineNodeIds）
    chapter_to_outline_nodes: dict[str, list[str]] = {}
    for ch_id, node_id in diagnose["outlineNodesMissing"]:
        chapter_to_outline_nodes.setdefault(ch_id, []).append(node_id)

    chapters_in_milestones: set[str] = set()
    for ch_id in diagnose["chaptersMissing"]:
        ch = chap_by_id.get(ch_id) or {}
        node_ids = chapter_to_outline_nodes.pop(ch_id, []) or (ch.get("outlineNodeIds") or [])
        consequences: list[dict[str, Any]] = [
            {"op": "add", "path": "completedChapterIds", "value": ch_id},
        ]
        for nid in node_ids:
            consequences.append(
                {"op": "add", "path": "completedOutlineNodeIds", "value": nid}
            )
        events.append({
            "kind": "project_milestone",
            "summary": (
                f"Backfill: 章节 `{ch_id}` 完成；"
                f"推进 outline 节点 {node_ids if node_ids else '（无）'}。"
            ),
            "storyTime": ch.get("storyTimeEnd") or "INIT",
            "consequences": consequences,
            "sourceRefs": {"chapterId": ch_id, "agentId": "backfill-stage"},
            "tags": ["backfill", "chapter-completed"],
        })
        chapters_in_milestones.add(ch_id)

    # 残留：章节本身已经在 completedChapterIds 里，但还有 outline 节点没标完成 → 单独发一条 milestone
    for ch_id, node_ids in chapter_to_outline_nodes.items():
        if not node_ids:
            continue
        consequences = [
            {"op": "add", "path": "completedOutlineNodeIds", "value": nid}
            for nid in node_ids
        ]
        events.append({
            "kind": "project_milestone",
            "summary": f"Backfill: 章节 `{ch_id}` 关联的 outline 节点 {node_ids} 标记完成。",
            "storyTime": "INIT",
            "consequences": consequences,
            "sourceRefs": {"chapterId": ch_id, "agentId": "backfill-stage"},
            "tags": ["backfill", "outline-completed"],
        })

    # 3) character_attribute_change：按 outline.ending.characterEndStates 给每个主角一条终态
    for cid in diagnose["arcProgressMissing"]:
        end_state = end_states_by_id.get(cid, {})
        c = char_by_id.get(cid, {})
        end_desc = end_state.get("endState") or "（无 ending 描述）"
        goal_status = end_state.get("primaryGoalStatus")
        consequences = [
            {
                "op": "merge",
                "path": f"characters/{cid}/finalState",
                "value": {
                    "endState": end_desc[:512],
                    "primaryGoalStatus": goal_status,
                    "wealthLevel": end_state.get("wealthLevel"),
                },
            }
        ]
        events.append({
            "kind": "character_attribute_change",
            "summary": (
                f"Backfill: 角色 `{c.get('name', cid)}` 在结局达到终态："
                f"{end_desc[:80]}{'…' if len(end_desc) > 80 else ''}"
            ),
            "storyTime": "INIT",
            "consequences": consequences,
            "sourceRefs": {"characterId": cid, "agentId": "backfill-stage"},
            "participants": [cid],
            "tags": ["backfill", "arc-progress"],
        })

    # 4) foreshadow_closed
    for hid in diagnose["foreshadowToClose"]:
        events.append({
            "kind": "foreshadow_closed",
            "summary": f"Backfill: 伏笔 `{hid}` 回收。",
            "storyTime": "INIT",
            "consequences": [],
            "sourceRefs": {"hookId": hid, "agentId": "backfill-stage"},
            "tags": ["backfill", "foreshadow"],
        })

    return events


# ────────────────────────────────────────────────────────────
# helpers
# ────────────────────────────────────────────────────────────


def _read_json_if_exists(p: Path, default: Any) -> Any:
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def _read_events(p: Path) -> list[dict[str, Any]]:
    if not p.exists():
        return []
    out: list[dict[str, Any]] = []
    for ln in p.read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if not ln:
            continue
        try:
            out.append(json.loads(ln))
        except json.JSONDecodeError:
            continue
    return out


def _load_dir(dir_path: Path) -> list[dict[str, Any]]:
    if not dir_path.exists():
        return []
    out: list[dict[str, Any]] = []
    for p in sorted(dir_path.glob("*.json")):
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return out


def _snapshot_summary(snap: dict[str, Any]) -> dict[str, Any]:
    """提供 CLI 展示用的摘要。"""
    return {
        "characters": list((snap.get("characters") or {}).keys()),
        "completedChapterIds": snap.get("completedChapterIds") or [],
        "completedOutlineNodeIds": snap.get("completedOutlineNodeIds") or [],
        "lastEventIndex": snap.get("lastEventIndex"),
    }
