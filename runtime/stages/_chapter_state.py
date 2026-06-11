# 该文件由 Cursor 自动生成
"""章节状态机 helper。

集中处理 chapters/chapters.json 中各 chapter.status 字段的读写，
避免每个 stage 都自己手写一遍 JSON 加载 / 状态校验 / 时间戳。

不强校验状态转换合法性（如不允许 PLANNED → CONFIRMED 跳跃），仅做以下兜底：
- updatedAt 总是覆盖；
- confirmedAt：在切到 CONFIRMED 时落；
- persistedAt：在切到 PERSISTED 时落；
- reviewSessionId：可选关联。
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VALID_STATUSES = (
    "PLANNED",
    "BEATS_AWAITING_HUMAN",
    "BEATS_READY",
    "DRAFTING_DONE",
    "AI_VALIDATING",
    "AI_VALIDATED",
    "AWAITING_HUMAN",
    "HUMAN_DISCUSSING",
    "HUMAN_REQUESTED_REVISION",
    "REVISING",
    "ESCALATED_TO_HUMAN",
    "CONFIRMED",
    "PERSISTED",
)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def chapters_path(project_root: Path) -> Path:
    return project_root / "chapters" / "chapters.json"


def load_chapters(project_root: Path) -> list[dict[str, Any]]:
    p = chapters_path(project_root)
    if not p.exists():
        return []
    return json.loads(p.read_text(encoding="utf-8"))


def save_chapters(project_root: Path, chapters: list[dict[str, Any]]) -> None:
    p = chapters_path(project_root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(chapters, ensure_ascii=False, indent=2), encoding="utf-8")


def get_chapter(project_root: Path, chapter_id: str) -> dict[str, Any] | None:
    chapters = load_chapters(project_root)
    return next((c for c in chapters if c.get("id") == chapter_id), None)


def set_status(
    project_root: Path,
    chapter_id: str,
    new_status: str,
    *,
    review_session_id: str | None = None,
    current_draft_version: int | None = None,
    note_append: str | None = None,
) -> dict[str, Any] | None:
    """切换章节状态。返回更新后的 chapter dict；找不到 chapter 返回 None。

    - 切到 CONFIRMED 时落 confirmedAt；
    - 切到 PERSISTED 时落 persistedAt；
    - 其余只更新 updatedAt。
    """
    if new_status not in VALID_STATUSES:
        raise ValueError(f"非法状态：{new_status}")

    chapters = load_chapters(project_root)
    target = next((c for c in chapters if c.get("id") == chapter_id), None)
    if target is None:
        return None

    target["status"] = new_status
    now = _now()
    target["updatedAt"] = now
    if new_status == "CONFIRMED" and not target.get("confirmedAt"):
        target["confirmedAt"] = now
    if new_status == "PERSISTED" and not target.get("persistedAt"):
        target["persistedAt"] = now
    if review_session_id:
        target["reviewSessionId"] = review_session_id
    if current_draft_version is not None:
        target["currentDraftVersion"] = int(current_draft_version)
    if note_append:
        existing = target.get("notes") or ""
        sep = " | " if existing else ""
        target["notes"] = (existing + sep + note_append)[:2048]

    save_chapters(project_root, chapters)
    return target


def safe_set_status(
    project_root: Path,
    chapter_id: str,
    new_status: str,
    **kwargs: Any,
) -> dict[str, Any] | None:
    """set_status 的容错版本：chapters.json 不存在 / chapter 不存在时静默返回 None。

    用于各 stage 中"尽力而为"地推进状态，不让状态机的小毛病阻断流水线。
    """
    p = chapters_path(project_root)
    if not p.exists():
        return None
    try:
        return set_status(project_root, chapter_id, new_status, **kwargs)
    except (ValueError, json.JSONDecodeError):
        return None
