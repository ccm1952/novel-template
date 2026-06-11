# 该文件由 Cursor 自动生成
"""Stage 3.5: AI Validation（章节级）。

对 drafts/<chapter_id>/scene-*.json 中的每个场景，分别跑：
- ContinuityCheckerAgent（事实/时间/在场/关系一致性，LLM）
- StyleAuditorAgent（StyleProfile rubric 7 维度评分，LLM）
- length_check（字数偏离，确定性）
- dialog_ratio_check（对白比例，确定性）

聚合产出 GateDecision，落盘到：
- drafts/<chapter_id>/ai-validation.json
- drafts/<chapter_id>/ai-validation.md（人读摘要）

事件：bible_revision（MVP 复用），summary 记录 pass/fail + 各等级 issue 数。

Gate 判定：
- critical 数 > critical_threshold（默认 0）→ 不过
- must 数 > must_threshold（默认 2）→ 不过
- style.overall < style_threshold（默认 0.6）→ 不过
- 否则通过
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..agents import AgentContext
from ..config import GlobalConfig, ProjectConfig
from ..errors import StageError
from ..events import append_event, materialize_current_snapshot
from ..llm import LLMClient
from ..dramatic_resolution import check_beat_scope_bleed
from ..skills import (
    check_intra_chapter_continuity,
    collect_longform_issues,
    detect_continuity_issues,
    dialog_ratio_check,
    is_longform_length,
    length_check,
    run_longform_incremental_audit,
    score_text_style,
)
from ..skills.intents_coverage import check_intents_coverage
from ..skills.longform_extra import resolve_length_category
from ..rules_prompt import should_validate_writing_directives
from ..skills.writing_directives_check import check_writing_directives
from ..writing_directives import should_validate_intents_coverage
from . import _chapter_state as cs
from ._hitl_policy import try_apply_auto_accept


def run(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    llm: LLMClient,
    chapter_id: str,
    force: bool = False,
    skip_llm_checks: bool = False,
) -> dict[str, Any]:
    """执行单章 AI 自检，返回 GateDecision dict。"""
    drafts_dir = project.project_root / "drafts" / chapter_id
    if not drafts_dir.exists():
        raise StageError(
            f"{drafts_dir.relative_to(project.project_root)} 不存在，请先跑 novel-cli chapter / drafts。"
        )

    scene_files = sorted(drafts_dir.glob("scene-*.json"))
    if not scene_files:
        raise StageError(f"{drafts_dir} 下没有 scene-*.json，请先完成 drafting。")

    out_path = drafts_dir / "ai-validation.json"
    if out_path.exists() and not force:
        raise StageError(
            f"{out_path.relative_to(project.project_root)} 已存在。用 --force 覆盖。"
        )

    # 加载 bible / state 上下文
    bible = project.project_root / "bible"
    style = _read_json_if_exists(bible / "style.json", {})
    chapters = _read_json_if_exists(project.project_root / "chapters" / "chapters.json", [])
    chapter = next((c for c in chapters if c.get("id") == chapter_id), None)
    if chapter is None:
        raise StageError(f"chapters.json 里找不到 {chapter_id}。")

    beats = _read_json_if_exists(project.project_root / "beats" / f"{chapter_id}.json", [])
    beat_by_id = {b.get("id"): b for b in beats if isinstance(b, dict)}

    rels_all = (_read_json_if_exists(bible / "relationships.json", {"items": []}) or {}).get("items", [])
    pids_chapter = set(chapter.get("participantIds", []))
    chars_dir = bible / "characters"
    relevant_chars: list[dict[str, Any]] = []
    if chars_dir.exists():
        for f in sorted(chars_dir.glob("*.json")):
            c = json.loads(f.read_text(encoding="utf-8"))
            if c.get("id") in pids_chapter:
                relevant_chars.append(c)
    relevant_rels = [
        r for r in rels_all
        if r.get("from") in pids_chapter and r.get("to") in pids_chapter
    ]

    snapshot = materialize_current_snapshot(project.project_root)
    events_recent = _read_recent_events(project.project_root, n=20)

    base_ctx = AgentContext(
        project=project,
        global_config=global_config,
        llm=llm,
        extra={},
    )

    validate_intents = should_validate_intents_coverage(project.raw)
    validate_wd = should_validate_writing_directives(project.raw)
    all_chars_by_id: dict[str, dict[str, Any]] = {}
    if chars_dir.exists():
        for f in sorted(chars_dir.glob("*.json")):
            c = json.loads(f.read_text(encoding="utf-8"))
            if c.get("id"):
                all_chars_by_id[c["id"]] = c

    # 逐场景跑校验
    per_scene_reports: list[dict[str, Any]] = []
    all_issues: list[dict[str, Any]] = []
    style_overalls: list[float] = []

    for f in scene_files:
        scene = json.loads(f.read_text(encoding="utf-8"))
        scene_id = scene.get("id", f.stem)
        beat = beat_by_id.get(scene.get("beatId"))

        scene_issues: list[dict[str, Any]] = []

        # 1) 确定性 skills
        scene_issues.extend(length_check(scene, beat))
        scene_issues.extend(dialog_ratio_check(scene, style))
        if validate_intents:
            scene_pids = scene.get("participants") or []
            scene_chars = [
                all_chars_by_id[p] for p in scene_pids
                if p in all_chars_by_id
            ]
            scene_issues.extend(check_intents_coverage(scene, characters=scene_chars))
        if validate_wd:
            scene_issues.extend(check_writing_directives(
                scene,
                project_root=project.project_root,
                project_raw=project.raw,
                chapter=chapter,
                style_profile=style,
            ))
        scene_issues.extend(check_beat_scope_bleed(scene, beat))

        style_payload: dict[str, Any] | None = None

        # 2) LLM-based skills（可跳过）
        if not skip_llm_checks:
            try:
                cont_issues = detect_continuity_issues(
                    base_ctx,
                    scene_draft=scene,
                    world_snapshot=snapshot,
                    characters=relevant_chars,
                    relationships=relevant_rels,
                    events_recent=events_recent,
                )
                scene_issues.extend(cont_issues)
            except Exception as e:  # noqa: BLE001 - 单个 scene 失败不应阻断全章
                scene_issues.append(_internal_issue(
                    scene_id, "continuity-checker", f"ContinuityChecker 调用失败：{e}"
                ))

            try:
                style_payload = score_text_style(
                    base_ctx, scene_draft=scene, style_profile=style
                )
                scene_issues.extend(style_payload.get("issues") or [])
                if isinstance(style_payload.get("overall"), (int, float)):
                    style_overalls.append(float(style_payload["overall"]))
            except Exception as e:  # noqa: BLE001
                scene_issues.append(_internal_issue(
                    scene_id, "style-auditor", f"StyleAuditor 调用失败：{e}"
                ))

        per_scene_reports.append({
            "sceneId": scene_id,
            "wordCount": scene.get("wordCount") or 0,
            "issueCount": len(scene_issues),
            "style": _style_brief(style_payload),
        })
        all_issues.extend(scene_issues)

    # 章内场景链：重复测验 / 时间倒流等（确定性，全章一次）
    all_scene_bodies = [
        json.loads(f.read_text(encoding="utf-8")) for f in scene_files
    ]
    for iss in check_intra_chapter_continuity(all_scene_bodies, beats_by_id=beat_by_id):
        row = dict(iss)
        row.setdefault("id", f"iss-{uuid.uuid4().hex[:12]}")
        all_issues.append(row)

    # 长篇 incremental 审计（Stage 3.5 增量，spec/pipeline.md §7.4）
    longform_pack: dict[str, Any] | None = None
    length_cat = resolve_length_category(project.project_root, project.raw)
    if is_longform_length(length_cat):
        outline = _read_json_if_exists(bible / "outline.json", {})
        all_chars = _load_all_characters(chars_dir)
        rels_raw = _read_json_if_exists(bible / "relationships.json", {"items": []})
        relationships = (
            rels_raw if isinstance(rels_raw, list) else (rels_raw.get("items") or [])
        )
        world_setting = _read_json_if_exists(bible / "world.json", {})
        all_events = _read_all_events(project.project_root)
        all_chapters = cs.load_chapters(project.project_root)
        longform_pack = run_longform_incremental_audit(
            project_root=project.project_root,
            chapter_id=chapter_id,
            length_category=length_cat,
            chapters=all_chapters,
            outline=outline,
            characters=all_chars,
            events=all_events,
            world_setting=world_setting,
            relationships=relationships,
            current_snapshot=snapshot,
        )
        for iss in collect_longform_issues(longform_pack):
            row = dict(iss)
            row.setdefault("id", f"iss-{uuid.uuid4().hex[:12]}")
            row.setdefault("createdBy", "ai-validation-stage:longform")
            all_issues.append(row)
        _write_longform_incremental_report(drafts_dir, longform_pack)

    # 聚合 + Gate 判定
    counts = _count_by_severity(all_issues)
    style_overall_avg = (
        sum(style_overalls) / len(style_overalls) if style_overalls else None
    )

    rt = (project.raw.get("runtime") or {}).get("aiValidation") or {}
    crit_th = int(rt.get("criticalThreshold", 0))
    must_th = int(rt.get("mustThreshold", 2))
    style_th = float(rt.get("styleThreshold", 0.60))

    fail_reasons: list[str] = []
    if counts["critical"] > crit_th:
        fail_reasons.append(f"critical 数 {counts['critical']} > 阈值 {crit_th}")
    if counts["must"] > must_th:
        fail_reasons.append(f"must 数 {counts['must']} > 阈值 {must_th}")
    if style_overall_avg is not None and style_overall_avg < style_th:
        fail_reasons.append(f"style.overall {style_overall_avg:.2f} < 阈值 {style_th:.2f}")
    passed = not fail_reasons

    gate_id = f"gd-{chapter_id}-aival-{uuid.uuid4().hex[:8]}"
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    gate: dict[str, Any] = {
        "id": gate_id,
        "projectId": project.id,
        "stage": "ai-validation",
        "scope": {"chapterId": chapter_id},
        "pass": passed,
        "score": {
            "overall": style_overall_avg if style_overall_avg is not None else 0.0,
            "dimensions": {},
            "rubricId": "style-fit",
        },
        "criticalCount": counts["critical"],
        "mustCount": counts["must"],
        "shouldCount": counts["should"],
        "niceCount": counts["nice"],
        "issues": all_issues[:256],
        "retryHint": "；".join(fail_reasons) if fail_reasons else "",
        "forceHumanIfFailAgain": True,
        "retryCount": 0,
        "maxRetries": int(rt.get("maxRetries", 1)),
        "nextAction": "proceed" if passed else "escalate_to_hitl",
        "createdAt": now,
        "createdBy": "ai-validation-stage",
        "notes": _build_notes(per_scene_reports, longform_pack=longform_pack),
    }

    # 落盘
    out_path.write_text(json.dumps(gate, ensure_ascii=False, indent=2), encoding="utf-8")
    (drafts_dir / "ai-validation.md").write_text(
        _to_markdown(gate, per_scene_reports), encoding="utf-8"
    )

    # 事件
    append_event(
        project.project_root,
        kind="bible_revision",
        project_id=project.id,
        summary=(
            f"AI Validation：{chapter_id} {'通过' if passed else '未通过'}"
            f"（critical={counts['critical']}, must={counts['must']}, "
            f"should={counts['should']}, style={style_overall_avg or 'n/a'}）"
        ),
        story_time=chapter.get("storyTimeStart") or "INIT",
        source_refs={
            "agentId": "ai-validation-stage",
            "stageId": "ai-validation",
            "chapterId": chapter_id,
            "gateDecisionId": gate_id,
        },
        tags=["ai-validation", chapter_id, "pass" if passed else "fail"],
    )

    # 状态推进 + 可选自动接受
    auto_result: dict[str, Any] | None = None
    if passed:
        auto_result = try_apply_auto_accept(
            project=project, chapter_id=chapter_id, gate=gate,
        )
        if auto_result and auto_result.get("autoAccepted"):
            gate["autoAccept"] = auto_result
            gate["nextAction"] = "auto_confirmed"
            out_path.write_text(json.dumps(gate, ensure_ascii=False, indent=2), encoding="utf-8")
            (drafts_dir / "ai-validation.md").write_text(
                _to_markdown(gate, per_scene_reports), encoding="utf-8"
            )
            return gate
        gate["autoAccept"] = auto_result or {"autoAccepted": False}
        cs.safe_set_status(project.project_root, chapter_id, "AI_VALIDATED")
    else:
        gate["autoAccept"] = {"autoAccepted": False, "reason": "gate 未通过"}
        cs.safe_set_status(project.project_root, chapter_id, "ESCALATED_TO_HUMAN")

    out_path.write_text(json.dumps(gate, ensure_ascii=False, indent=2), encoding="utf-8")
    (drafts_dir / "ai-validation.md").write_text(
        _to_markdown(gate, per_scene_reports), encoding="utf-8"
    )
    return gate


# ─── helpers ─────────────────────────────────────────────────


def _read_json_if_exists(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _load_all_characters(chars_dir: Path) -> list[dict[str, Any]]:
    if not chars_dir.exists():
        return []
    out: list[dict[str, Any]] = []
    for f in sorted(chars_dir.glob("*.json")):
        try:
            out.append(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return out


def _read_all_events(project_root: Path) -> list[dict[str, Any]]:
    p = project_root / "state" / "events.jsonl"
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


def _write_longform_incremental_report(
    drafts_dir: Path,
    pack: dict[str, Any] | None,
) -> None:
    if not pack or not pack.get("enabled"):
        return
    path = drafts_dir / "longform-incremental.json"
    path.write_text(
        json.dumps(pack, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _read_recent_events(project_root: Path, n: int = 20) -> list[dict[str, Any]]:
    p = project_root / "state" / "events.jsonl"
    if not p.exists():
        return []
    lines = p.read_text(encoding="utf-8").splitlines()[-n:]
    out: list[dict[str, Any]] = []
    for ln in lines:
        ln = ln.strip()
        if not ln:
            continue
        try:
            out.append(json.loads(ln))
        except json.JSONDecodeError:
            continue
    return out


def _count_by_severity(issues: list[dict[str, Any]]) -> dict[str, int]:
    counts = {"critical": 0, "must": 0, "should": 0, "nice": 0, "info": 0}
    for it in issues:
        sev = it.get("severity", "info")
        if sev in counts:
            counts[sev] += 1
    return counts


def _internal_issue(scene_id: str, who: str, message: str) -> dict[str, Any]:
    return {
        "id": f"iss-{uuid.uuid4().hex[:12]}",
        "severity": "info",
        "category": "other",
        "ruleId": "internal-skill-failure",
        "message": message,
        "createdBy": f"skill:{who}",
        "location": {"type": "scene", "ref": scene_id},
    }


def _style_brief(payload: dict[str, Any] | None) -> dict[str, Any]:
    if not payload:
        return {}
    return {
        "overall": payload.get("overall"),
        "dimensions": payload.get("dimensions", {}),
        "positiveNotes": payload.get("positiveNotes", []),
    }


def _build_notes(
    per_scene: list[dict[str, Any]],
    longform_pack: dict[str, Any] | None = None,
) -> str:
    parts = []
    for r in per_scene:
        style = r.get("style") or {}
        ov = style.get("overall")
        ov_s = f"{ov:.2f}" if isinstance(ov, (int, float)) else "n/a"
        parts.append(f"{r['sceneId']} 字数 {r['wordCount']} / issue {r['issueCount']} / style {ov_s}")
    if longform_pack and longform_pack.get("enabled") and not longform_pack.get("skipped"):
        lf = longform_pack.get("skills") or {}
        parts.append(
            "longform incremental: "
            + ", ".join(
                f"{k}={v.get('score')}" for k, v in lf.items()
                if isinstance(v, dict) and k != "llm_supplement"
            )
        )
    return "；".join(parts)[:2048]


def _to_markdown(gate: dict[str, Any], per_scene: list[dict[str, Any]]) -> str:
    status_zh = "✓ 通过" if gate.get("pass") else "✗ 未通过"
    score = gate.get("score") or {}
    overall = score.get("overall")
    overall_s = f"{overall:.2f}" if isinstance(overall, (int, float)) else "n/a"

    lines = [
        f"# AI Validation Report — {gate.get('scope', {}).get('chapterId', '?')}",
        "",
        f"- 状态：**{status_zh}**",
        f"- 风格综合分（章平均）：{overall_s}",
        f"- Issue 计数：critical={gate.get('criticalCount', 0)}, "
        f"must={gate.get('mustCount', 0)}, should={gate.get('shouldCount', 0)}, "
        f"nice={gate.get('niceCount', 0)}",
        f"- nextAction：`{gate.get('nextAction')}`",
    ]
    if gate.get("retryHint"):
        lines.append(f"- 未通过原因：{gate['retryHint']}")
    lines.append("")
    lines.append("## 各场景概览")
    lines.append("")
    lines.append("| 场景 | 字数 | issue 数 | 风格 overall |")
    lines.append("| --- | ---: | ---: | ---: |")
    for r in per_scene:
        style = r.get("style") or {}
        ov = style.get("overall")
        ov_s = f"{ov:.2f}" if isinstance(ov, (int, float)) else "—"
        lines.append(
            f"| `{r['sceneId']}` | {r['wordCount']} | {r['issueCount']} | {ov_s} |"
        )

    lines.append("")
    lines.append("## Issues 详情")
    lines.append("")
    issues = gate.get("issues") or []
    if not issues:
        lines.append("（无）")
    else:
        for it in issues:
            sev = it.get("severity", "?")
            cat = it.get("category", "?")
            rule = it.get("ruleId", "?")
            loc = it.get("location") or {}
            ref = loc.get("ref", "?")
            msg = it.get("message", "")
            sugg = it.get("suggestion") or ""
            lines.append(f"- **[{sev}/{cat}]** `{rule}` @ `{ref}` — {msg}")
            if sugg:
                lines.append(f"  - 建议：{sugg}")
    return "\n".join(lines) + "\n"
