# 该文件由 Cursor 自动生成
"""批量章节流水线：beats → review-beats → chapter → persist。"""
from __future__ import annotations

import json
from typing import Any

from ..config import GlobalConfig, ProjectConfig
from ..errors import StageError
from ..llm import LLMClient
from . import _chapter_state as cs
from . import ai_validation as ai_stage
from . import beat_planning as beat_stage
from . import beat_review as beat_review_stage
from . import drafting as draft_stage
from . import persist as persist_stage


def _chapter_in_range(
    ch: dict[str, Any],
    *,
    from_id: str | None,
    to_id: str | None,
) -> bool:
    if from_id and ch.get("id") == from_id:
        return True
    if to_id and ch.get("id") == to_id:
        return True
    if from_id or to_id:
        # 区间模式：在 from..to 的 index 之间
        return False
    return True


def _filter_chapters(
    chapters: list[dict[str, Any]],
    *,
    from_id: str | None,
    to_id: str | None,
    only_planned: bool,
) -> list[dict[str, Any]]:
    ordered = sorted(chapters, key=lambda c: int(c.get("index") or 0))
    if from_id:
        start_idx = next(
            (i for i, c in enumerate(ordered) if c.get("id") == from_id), 0,
        )
    else:
        start_idx = 0
    if to_id:
        end_idx = next(
            (i for i, c in enumerate(ordered) if c.get("id") == to_id),
            len(ordered) - 1,
        )
    else:
        end_idx = len(ordered) - 1
    if from_id or to_id:
        ordered = ordered[start_idx : end_idx + 1]

    if only_planned:
        return [c for c in ordered if c.get("status") == "PLANNED"]
    return ordered


def run(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    llm: LLMClient,
    from_chapter: str | None = None,
    to_chapter: str | None = None,
    only_planned: bool = True,
    auto_accept_beats: bool = True,
    auto_persist: bool = True,
    stop_on_fail: bool = True,
    force: bool = False,
) -> dict[str, Any]:
    """逐章跑 beats → review-beats → chapter →（可选）persist。"""
    chapters_p = project.project_root / "chapters" / "chapters.json"
    if not chapters_p.exists():
        raise StageError("缺少 chapters/chapters.json。")
    all_chapters = json.loads(chapters_p.read_text(encoding="utf-8"))
    targets = _filter_chapters(
        all_chapters,
        from_id=from_chapter,
        to_id=to_chapter,
        only_planned=only_planned,
    )
    if not targets:
        raise StageError("没有符合条件的章节可批量处理。")

    results: list[dict[str, Any]] = []
    for ch in targets:
        cid = ch["id"]
        step_log: list[str] = []
        try:
            beats_p = project.project_root / "beats" / f"{cid}.json"
            status = cs.get_chapter(project.project_root, cid)
            status = (status or ch).get("status", "PLANNED")

            if status == "PLANNED" or (force and not beats_p.exists()):
                beat_stage.run(
                    project=project, global_config=global_config, llm=llm,
                    chapter_id=cid, force=force,
                )
                step_log.append("beats")
                status = "BEATS_AWAITING_HUMAN"

            if status == "BEATS_AWAITING_HUMAN":
                if not auto_accept_beats:
                    raise StageError(f"{cid} 待 Beat 确认，请加 --accept-beats 或手动 review-beats。")
                beat_review_stage.run_accept(
                    project=project, global_config=global_config,
                    chapter_id=cid, author="batch",
                )
                step_log.append("review-beats")
                status = "BEATS_READY"

            if status in ("BEATS_READY", "DRAFTING_DONE", "AI_VALIDATED", "ESCALATED_TO_HUMAN"):
                draft_stage.run(
                    project=project, global_config=global_config, llm=llm,
                    chapter_id=cid, force=force,
                )
                step_log.append("drafting")
                val_path = project.project_root / "drafts" / cid / "ai-validation.json"
                if not val_path.exists() or force:
                    gate = ai_stage.run(
                        project=project, global_config=global_config, llm=llm,
                        chapter_id=cid, force=force,
                    )
                else:
                    gate = json.loads(val_path.read_text(encoding="utf-8"))
                step_log.append("ai-validation")

                if not gate.get("pass") and stop_on_fail:
                    results.append({
                        "chapterId": cid, "ok": False,
                        "steps": step_log, "error": "ai-validation 未通过",
                        "gate": gate,
                    })
                    break

                status = (cs.get_chapter(project.project_root, cid) or {}).get("status", "")

            if status == "CONFIRMED" and auto_persist:
                persist_stage.run(
                    project=project, global_config=global_config,
                    chapter_id=cid, force=force,
                )
                step_log.append("persist")
                status = "PERSISTED"

            results.append({
                "chapterId": cid,
                "ok": True,
                "steps": step_log,
                "finalStatus": status,
            })

            if status in ("AI_VALIDATED", "AWAITING_HUMAN", "ESCALATED_TO_HUMAN") and stop_on_fail:
                results[-1]["ok"] = False
                results[-1]["error"] = "待人工 review，批量停止"
                break

        except StageError as e:
            results.append({
                "chapterId": cid, "ok": False,
                "steps": step_log, "error": str(e),
            })
            if stop_on_fail:
                break

    ok_count = sum(1 for r in results if r.get("ok"))
    return {
        "processed": len(results),
        "succeeded": ok_count,
        "results": results,
    }
