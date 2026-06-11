# 该文件由 Cursor 自动生成
"""Stage 2.A′: Beat 规划 HITL。

BeatPlanner 产出 beats/<chapter>.json 后，用户确认再进入正文写作（BEATS_READY）。
"""
from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config import GlobalConfig, ProjectConfig
from ..errors import StageError
from ..events import append_event
from ..beat_chain import check_beat_hook_chain, format_beat_chain_issues
from ..validators import validate_against
from . import _chapter_state as cs


def _strict_beat_chain(project: ProjectConfig) -> bool:
    rt = project.raw.get("runtime") or {}
    return not bool(rt.get("relaxBeatChainCheck", False))


def _enforce_beat_chain(project: ProjectConfig, beats: list[dict[str, Any]]) -> None:
    if not _strict_beat_chain(project):
        return
    issues = check_beat_hook_chain(beats)
    must = [i for i in issues if i.get("severity") == "must"]
    if must:
        raise StageError(
            "Beat 链校验未通过，无法 accept：\n"
            + format_beat_chain_issues(must)
            + "\n\n请修改 beats/<chapter>.json 的 hook，或 "
            f"novel-cli review-beats {project.id} <chapter> --revise \"...\" 重规划。"
        )


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _beat_review_path(project: ProjectConfig, chapter_id: str) -> Path:
    return project.project_root / "drafts" / chapter_id / "beat-plan-review.json"


def _load_beats(project: ProjectConfig, chapter_id: str) -> list[dict[str, Any]]:
    beats_p = project.project_root / "beats" / f"{chapter_id}.json"
    if not beats_p.exists():
        raise StageError(
            f"缺少 beats/{chapter_id}.json，请先跑 novel-cli beats {project.id} {chapter_id}。"
        )
    beats = json.loads(beats_p.read_text(encoding="utf-8"))
    if not isinstance(beats, list) or not beats:
        raise StageError(f"beats/{chapter_id}.json 内容异常（需为非空 Beat 数组）。")
    return beats


def _load_or_create_review(
    project: ProjectConfig,
    chapter: dict[str, Any],
) -> dict[str, Any]:
    chapter_id = chapter["id"]
    path = _beat_review_path(project, chapter_id)
    version = int(chapter.get("beatPlanVersion") or 1)
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass
    short = chapter_id[3:] if chapter_id.startswith("ch-") else chapter_id
    now = _now()
    return {
        "id": f"bpr-{short}",
        "projectId": project.id,
        "chapterId": chapter_id,
        "beatPlanVersion": version,
        "state": "AWAITING_HUMAN",
        "messages": [],
        "createdAt": now,
        "updatedAt": now,
    }


def _save_review(project: ProjectConfig, chapter_id: str, review: dict[str, Any]) -> None:
    path = _beat_review_path(project, chapter_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    review["updatedAt"] = _now()
    path.write_text(json.dumps(review, ensure_ascii=False, indent=2), encoding="utf-8")


def _validate_review_with_schemas(review: dict[str, Any], schemas_dir: Path) -> None:
    errs = validate_against(review, "BeatPlanReview", schemas_dir)
    if errs:
        raise StageError(
            f"beat-plan-review.json 不符合 schema：{'; '.join(errs[:3])}"
        )


def _require_chapter_awaiting(project: ProjectConfig, chapter_id: str) -> dict[str, Any]:
    chapter = cs.get_chapter(project.project_root, chapter_id)
    if chapter is None:
        raise StageError(f"chapters.json 里找不到 {chapter_id}。")
    status = chapter.get("status")
    if status != "BEATS_AWAITING_HUMAN":
        raise StageError(
            f"章节 {chapter_id} 状态为 {status}，当前不可审稿。"
            f"（需要 BEATS_AWAITING_HUMAN；若已确认可 novel-cli chapter）"
        )
    return chapter


def format_beats_summary(beats: list[dict[str, Any]], chapter: dict[str, Any]) -> str:
    lines = [
        f"章节：{chapter.get('title', chapter.get('id'))}",
        f"梗概：{chapter.get('summary', '（无）')}",
        f"预估字数：{chapter.get('estimatedWords', '—')}",
        "",
        "Beat 列表：",
    ]
    total_words = 0
    for b in beats:
        ew = int(b.get("expectedWords") or 0)
        total_words += ew
        lines.append(
            f"  {b.get('index', '?')}. {b.get('title') or b.get('purpose', b.get('id'))}"
            f"  ~{ew} 字  张力 {b.get('tensionLevel', '?')}"
            f"  参与 {len(b.get('participantIds') or [])} 人"
        )
    lines.append(f"\nBeat 字数合计：{total_words}")
    est = chapter.get("estimatedWords")
    if est:
        diff = abs(total_words - int(est)) / max(int(est), 1)
        if diff > 0.2:
            lines.append(f"⚠ 与 Chapter.estimatedWords={est} 偏差 {diff:.0%}（建议 ≤20%）")
    return "\n".join(lines)


def run_accept(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    chapter_id: str,
    author: str = "human",
) -> dict[str, Any]:
    chapter = _require_chapter_awaiting(project, chapter_id)
    beats = _load_beats(project, chapter_id)
    _enforce_beat_chain(project, beats)
    review = _load_or_create_review(project, chapter)
    now = _now()

    review["state"] = "CONFIRMED"
    review["beatsSnapshot"] = beats
    review["confirmedAt"] = now
    review["confirmedBy"] = author
    review["messages"].append({
        "id": f"msg-{uuid.uuid4().hex[:8]}",
        "role": "human",
        "ts": now,
        "content": "accept beat plan",
        "author": author,
    })
    _validate_review_with_schemas(review, global_config.schemas_dir)
    _save_review(project, chapter_id, review)

    chapters = cs.load_chapters(project.project_root)
    for ch in chapters:
        if ch.get("id") == chapter_id:
            ch["beatPlanConfirmedAt"] = now
            ch["beatPlanConfirmedBy"] = author
            ch.setdefault("beatPlanVersion", review.get("beatPlanVersion", 1))
            break
    cs.save_chapters(project.project_root, chapters)
    cs.set_status(project.project_root, chapter_id, "BEATS_READY")

    append_event(
        project.project_root,
        kind="beat_plan_confirmed",
        project_id=project.id,
        summary=f"Beat 规划已确认：{chapter_id}（{len(beats)} 个 beat）",
        story_time=chapter.get("storyTimeStart") or "INIT",
        source_refs={
            "agentId": "beat-review",
            "stageId": "beat-hitl",
            "chapterId": chapter_id,
            "beatPlanVersion": review.get("beatPlanVersion", 1),
        },
        tags=["beat-plan", chapter_id],
    )

    return {"kind": "accept", "review": review, "beats": beats}


def run_request_revision(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    chapter_id: str,
    notes: str,
    author: str = "human",
) -> dict[str, Any]:
    chapter = _require_chapter_awaiting(project, chapter_id)
    review = _load_or_create_review(project, chapter)
    now = _now()

    review["state"] = "REVISION_REQUESTED"
    review["revisionNotes"] = notes[:2048]
    review["messages"].append({
        "id": f"msg-{uuid.uuid4().hex[:8]}",
        "role": "human",
        "ts": now,
        "content": notes,
        "author": author,
    })
    _save_review(project, chapter_id, review)

    beats_p = project.project_root / "beats" / f"{chapter_id}.json"
    if beats_p.exists():
        beats_p.unlink()

    cs.set_status(project.project_root, chapter_id, "PLANNED")

    append_event(
        project.project_root,
        kind="beat_plan_revision",
        project_id=project.id,
        summary=f"Beat 规划要求修订：{chapter_id} — {notes[:120]}",
        story_time=chapter.get("storyTimeStart") or "INIT",
        source_refs={
            "agentId": "beat-review",
            "stageId": "beat-hitl",
            "chapterId": chapter_id,
        },
        tags=["beat-plan", chapter_id],
    )

    return {"kind": "request_revision", "review": review, "notes": notes}


def run_repl(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    chapter_id: str,
    author: str = "human",
    input_fn: Callable[[str], str] | None = None,
    output_fn: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """交互式 Beat 审稿。命令：accept / revise <备注> / show / quit"""
    chapter = _require_chapter_awaiting(project, chapter_id)
    beats = _load_beats(project, chapter_id)
    read = input_fn or input
    write = output_fn or print

    write(format_beats_summary(beats, chapter))
    write("")
    write("命令：accept | revise <备注> | show | quit")

    while True:
        try:
            line = read("review-beats> ").strip()
        except (EOFError, KeyboardInterrupt):
            return {"kind": "quit", "review": _load_or_create_review(project, chapter)}

        if not line:
            continue
        low = line.lower()
        if low in ("quit", "q", "exit"):
            return {"kind": "quit", "review": _load_or_create_review(project, chapter)}
        if low == "show":
            beats = _load_beats(project, chapter_id)
            write(format_beats_summary(beats, chapter))
            continue
        if low == "accept":
            return run_accept(
                project=project, global_config=global_config,
                chapter_id=chapter_id, author=author,
            )
        if low.startswith("revise "):
            notes = line[7:].strip()
            if not notes:
                write("请提供修订备注，例如：revise 第二 beat 张力不足")
                continue
            return run_request_revision(
                project=project, global_config=global_config,
                chapter_id=chapter_id, notes=notes, author=author,
            )
        write("未知命令。可用：accept / revise <备注> / show / quit")
