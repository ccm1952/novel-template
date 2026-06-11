# 该文件由 Cursor 自动生成
"""事件源（events.jsonl）追加 + 重放。

简化版实现 spec/orchestrator/event-replay.md：
- append(event)：追加到 state/events.jsonl，自增 realIndex
- replay(project_root)：从 events.jsonl 全量重放，生成 WorldSnapshot
- consequences 支持的 op：set / add / remove / inc / mul / merge / relation_update

MVP 不实现：
- 增量 snapshot 物化（每次都从 0 全量重放，对短篇够用）
- hash_snapshot
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .errors import NovelError


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _new_event_id() -> str:
    return str(uuid.uuid4())


def append_event(
    project_root: Path,
    *,
    kind: str,
    project_id: str,
    summary: str,
    story_time: str,
    consequences: list[dict[str, Any]] | None = None,
    source_refs: dict[str, Any] | None = None,
    participants: list[str] | None = None,
    location: str | None = None,
    causes: list[str] | None = None,
    information_propagation: dict[str, Any] | None = None,
    tags: list[str] | None = None,
    custom_kind: str | None = None,
) -> dict[str, Any]:
    """追加一条事件到 state/events.jsonl。返回完整事件对象。"""
    events_path = project_root / "state" / "events.jsonl"
    events_path.parent.mkdir(parents=True, exist_ok=True)

    real_index = _next_real_index(events_path)
    event: dict[str, Any] = {
        "id": _new_event_id(),
        "projectId": project_id,
        "kind": kind,
        "createdAt": _utcnow_iso(),
        "storyTime": story_time,
        "realIndex": real_index,
        "summary": summary,
        "consequences": consequences or [],
    }
    if custom_kind and kind == "custom":
        event["customKind"] = custom_kind
    if source_refs:
        event["sourceRefs"] = source_refs
    if participants:
        event["participants"] = participants
    if location:
        event["location"] = location
    if causes:
        event["causes"] = causes
    if information_propagation:
        event["informationPropagation"] = information_propagation
    if tags:
        event["tags"] = tags

    with events_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")
    return event


def _next_real_index(events_path: Path) -> int:
    if not events_path.exists():
        return 1
    last_idx = 0
    with events_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                last_idx = max(last_idx, int(json.loads(line).get("realIndex", 0)))
            except (json.JSONDecodeError, ValueError):
                continue
    return last_idx + 1


def _empty_snapshot() -> dict[str, Any]:
    """与 WorldSnapshot.schema.json 对齐的初始快照。"""
    return {
        "projectId": "",
        "storyTime": "INIT",
        "lastEventId": "",
        "lastEventIndex": 0,
        "characters": {},
        "relationships": {},
        "world": {
            "openHooks": [],
            "publicFacts": [],
        },
        "completedChapterIds": [],
        "completedOutlineNodeIds": [],
        "meta": {
            "projectStatus": "INIT",
            "completedChapterIds": [],
            "completedOutlineNodeIds": [],
        },
    }


def replay_event_list(events: list[dict[str, Any]]) -> dict[str, Any]:
    """对给定事件列表全量重放（供长篇按章截断快照）。"""
    snapshot = _empty_snapshot()
    if not events:
        return snapshot
    ordered = sorted(events, key=lambda e: int(e.get("realIndex", 0)))
    for ev in ordered:
        _apply_event(snapshot, ev)
    _merge_to_toplevel(snapshot, "completedChapterIds")
    _merge_to_toplevel(snapshot, "completedOutlineNodeIds")
    return snapshot


def replay(project_root: Path) -> dict[str, Any]:
    """全量重放 events.jsonl，生成最新 WorldSnapshot。

    返回最小可用快照结构（与 WorldSnapshot.schema.json 的核心字段对齐）：
    {
      "projectId": str,
      "storyTime": str,           # 最后一条事件的 storyTime
      "lastEventId": str,
      "lastEventIndex": int,
      "characters": {...},
      "relationships": {...},
      "meta": {...}
    }
    """
    events_path = project_root / "state" / "events.jsonl"
    if not events_path.exists():
        return _empty_snapshot()

    events: list[dict[str, Any]] = []
    with events_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            events.append(json.loads(line))

    return replay_event_list(events)


def _merge_to_toplevel(snapshot: dict[str, Any], key: str) -> None:
    """把 meta/<key> 与顶层 <key> 合并，去重并写回顶层。"""
    meta_list = (snapshot.get("meta") or {}).get(key) or []
    top_list = snapshot.get(key) or []
    seen: dict[str, None] = {}
    out: list[str] = []
    for v in meta_list + top_list:
        if v not in seen:
            seen[v] = None
            out.append(v)
    snapshot[key] = out


def _apply_event(snapshot: dict[str, Any], event: dict[str, Any]) -> None:
    snapshot["projectId"] = event.get("projectId", snapshot["projectId"])
    snapshot["storyTime"] = event.get("storyTime", snapshot["storyTime"])
    snapshot["lastEventId"] = event.get("id", snapshot["lastEventId"])
    snapshot["lastEventIndex"] = int(event.get("realIndex", snapshot["lastEventIndex"]))

    for cons in event.get("consequences", []) or []:
        op = cons.get("op")
        path = cons.get("path", "")
        value = cons.get("value")
        if not op or not path:
            continue
        try:
            _apply_op(snapshot, op, path, value)
        except Exception as e:
            raise NovelError(
                f"应用 event {event.get('id')} 的 consequence 失败：{op} {path} → {e}"
            ) from e


def _apply_op(snapshot: dict[str, Any], op: str, path: str, value: Any) -> None:
    parts = path.split("/")
    if op == "set":
        _set_path(snapshot, parts, value)
        return
    if op == "merge":
        cur = _get_path(snapshot, parts) or {}
        if not isinstance(cur, dict) or not isinstance(value, dict):
            _set_path(snapshot, parts, value)
            return
        cur.update(value)
        _set_path(snapshot, parts, cur)
        return
    if op == "add":
        cur = _get_path(snapshot, parts)
        if cur is None:
            cur = []
            _set_path(snapshot, parts, cur)
        if isinstance(cur, list):
            cur.append(value)
        else:
            _set_path(snapshot, parts, value)
        return
    if op == "remove":
        cur = _get_path(snapshot, parts)
        if isinstance(cur, list):
            try:
                cur.remove(value)
            except ValueError:
                pass
            return
        # 视为删除字段
        parent = _get_path(snapshot, parts[:-1])
        if isinstance(parent, dict) and parts[-1] in parent:
            del parent[parts[-1]]
        return
    if op == "inc":
        cur = _get_path(snapshot, parts) or 0
        _set_path(snapshot, parts, (cur if isinstance(cur, (int, float)) else 0) + float(value))
        return
    if op == "mul":
        cur = _get_path(snapshot, parts) or 0
        _set_path(snapshot, parts, (cur if isinstance(cur, (int, float)) else 0) * float(value))
        return
    if op == "relation_update":
        # value 是 metrics 增量；累加 / clip 到 [-1,1] / [0,1]
        cur = _get_path(snapshot, parts) or {"metrics": {}}
        if "metrics" not in cur:
            cur = {"metrics": cur}
        metrics = dict(cur.get("metrics", {}))
        for k, delta in (value or {}).items():
            base = float(metrics.get(k, 0))
            new = base + float(delta)
            if k in ("rivalry", "intimacy"):
                new = max(0.0, min(1.0, new))
            else:
                new = max(-1.0, min(1.0, new))
            metrics[k] = new
        cur["metrics"] = metrics
        _set_path(snapshot, parts, cur)
        return
    # 未知 op：忽略（保留前向兼容）


def _get_path(obj: dict[str, Any], parts: list[str]) -> Any:
    cur: Any = obj
    for p in parts:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(p)
    return cur


def _set_path(obj: dict[str, Any], parts: list[str], value: Any) -> None:
    cur: dict[str, Any] = obj
    for p in parts[:-1]:
        nxt = cur.get(p)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[p] = nxt
        cur = nxt
    cur[parts[-1]] = value


def read_events_list(project_root: Path) -> list[dict[str, Any]]:
    """读取 events.jsonl 为列表（不含空行）。"""
    events_path = project_root / "state" / "events.jsonl"
    if not events_path.exists():
        return []
    out: list[dict[str, Any]] = []
    with events_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def replay_until_story_time(
    project_root: Path,
    story_time: str,
) -> dict[str, Any]:
    """重放 storyTime ≤ 截止值 的事件子集（含 storyTime=INIT 的元数据事件）。"""
    events = read_events_list(project_root)
    if not events:
        return _empty_snapshot()
    cutoff = (story_time or "").strip()
    if not cutoff:
        return replay_event_list(events)
    subset = [
        e for e in events
        if (e.get("storyTime") or "INIT") == "INIT"
        or str(e.get("storyTime") or "") <= cutoff
    ]
    return replay_event_list(subset)


def materialize_current_snapshot(project_root: Path) -> dict[str, Any]:
    """重放 events.jsonl，把结果写入 state/current.json，返回快照对象。"""
    snapshot = replay(project_root)
    out = project_root / "state" / "current.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    return snapshot
