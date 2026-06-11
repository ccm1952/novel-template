# 该文件由 Cursor 自动生成
"""Stage 5 · qa（全文终审）。

输入：
  - chapters/chapters.json（章节状态）
  - drafts/<chapterId>/ai-validation.json（每章 AI 自检报告，由 Stage 3.5 产出）
  - bible/outline.json + bible/style.json + bible/characters/*.json
  - state/current.json（最新 WorldSnapshot）
  - state/events.jsonl（事件流）

输出：
  - qa/final-qa.json（GateDecision，stage=qa）
  - qa/final-qa.md（人读报告）
  - 事件 bible_revision（含 gateDecisionId）

通过条件：
  - critical == 0
  - overall >= threshold（默认 0.80，可被 .env NOVEL_QA_THRESHOLD 或 project.json.runtime.qaThreshold 覆盖）
  - 结局闭合：check_ending_closure 给出 endingNodeCompleted=True

打分规则参见 spec/rubrics/final-qa.rubric.md，本 stage 程序化复刻其 8 个权重维度：
  - 全文事实一致 0.20     ← 全文 critical / must 数线性扣分
  - 结局可达性闭合 0.15   ← check_ending_closure
  - 人物弧线落实 0.15     ← check_arc_progress_global
  - 关系演化合理 0.10     ← 全文 issues 中 category=relationship 数
  - 伏笔回收 0.10        ← check_foreshadow_closure
  - 整体节奏 0.10        ← 全文 should/nice/pacing 类 issues 反推
  - 风格统一 0.10        ← check_style_consistency
  - 主题表达 0.10        ← 静态 0.85（Phase 4 升级到 LLM 判断）

可选开关：
  - use_llm_director=True：把程序化 GateDecision 草稿丢给 Director Agent 再覆写
                          retryHint / nextAction（3.C 实装）；MVP 占位接口
  - deep=True：跑一次全文 LLM 跨章一致性扫描，issues 合并到本 stage（3.D 实装）
  - longform_llm=True：长篇（novella/novel）在程序化 longform skill 后再调 LLM 补漏
"""
from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..agents import AgentContext
from ..config import GlobalConfig, ProjectConfig
from ..errors import LLMError, LLMSchemaError, StageError
from ..events import append_event, materialize_current_snapshot
from ..llm import LLMClient
from ..skills import (
    check_arc_progress_global,
    check_ending_closure,
    check_foreshadow_closure,
    check_style_consistency,
    collect_longform_issues,
    is_longform_length,
    run_longform_final_audit,
)
from . import _chapter_state as cs

# ────────────────────────────────────────────────────────────


def run(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    llm: LLMClient | None = None,
    force: bool = False,
    use_llm_director: bool = False,
    deep: bool = False,
    longform_llm: bool = False,
) -> dict[str, Any]:
    """跑全文终审。返回 GateDecision dict。"""
    qa_dir = project.project_root / "qa"
    qa_dir.mkdir(parents=True, exist_ok=True)
    gate_path = qa_dir / "final-qa.json"
    md_path = qa_dir / "final-qa.md"
    if gate_path.exists() and not force:
        raise StageError(
            f"{gate_path.relative_to(project.project_root)} 已存在。用 --force 覆盖。"
        )

    # ── 1. 收集输入数据 ──
    chapters = cs.load_chapters(project.project_root)
    if not chapters:
        raise StageError("chapters/chapters.json 缺失或空，请先跑 novel-cli split。")

    # status 接受 CONFIRMED 或 PERSISTED（按 Q5 选项 B）
    eligible_statuses = {"CONFIRMED", "PERSISTED"}
    unready = [
        c["id"] for c in chapters
        if c.get("status") not in eligible_statuses
    ]
    if unready:
        raise StageError(
            f"以下章节尚未 CONFIRMED/PERSISTED，无法终审：{unready}\n"
            "请先跑 chapter / review accept / persist。"
        )

    bible = project.project_root / "bible"
    outline = _read_json_if_exists(bible / "outline.json", {})
    characters = _load_characters(bible / "characters")
    # 强制 re-materialize：上游 stage（review accept / persist 等）append 事件后
    # 不会同步写 state/current.json，直接读容易拿到滞后版本，导致跨章 skill
    # （ending closure / arc progress）误判。此处显式重建一次。
    current_snap = materialize_current_snapshot(project.project_root)
    events = _read_events(project.project_root / "state" / "events.jsonl")

    # 每章 ai-validation 报告（不强制要求全有；缺的章节不计入风格统一）
    chapter_ai_validations: list[dict[str, Any]] = []
    for ch in chapters:
        ai_path = project.project_root / "drafts" / ch["id"] / "ai-validation.json"
        if ai_path.exists():
            try:
                chapter_ai_validations.append(json.loads(ai_path.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                continue

    # ── 2. 跑 4 个跨章 skill ──
    ending_res = check_ending_closure(
        outline=outline,
        current_snapshot=current_snap,
        characters=characters,
    )
    foreshadow_res = check_foreshadow_closure(
        events=events,
        outline=outline,
        current_snapshot=current_snap,
    )
    arc_res = check_arc_progress_global(
        characters=characters,
        events=events,
    )
    style_res = check_style_consistency(
        chapter_ai_validations=chapter_ai_validations,
    )

    length_category = _resolve_length_category(project)
    longform_pack: dict[str, Any] | None = None
    if is_longform_length(length_category):
        rels_raw = _read_json_if_exists(bible / "relationships.json", {"items": []})
        relationships = (
            rels_raw if isinstance(rels_raw, list) else (rels_raw.get("items") or [])
        )
        world_setting = _read_json_if_exists(bible / "world.json", {})
        longform_pack = run_longform_final_audit(
            length_category=length_category,
            chapters=chapters,
            outline=outline,
            characters=characters,
            events=events,
            project_root=project.project_root,
            world_setting=world_setting,
            relationships=relationships,
        )
        if longform_llm and llm is not None and longform_pack.get("enabled"):
            longform_pack = _apply_longform_llm(
                longform_pack,
                llm=llm,
                project=project,
                global_config=global_config,
                chapters=chapters,
                length_category=length_category,
            )

    # ── 3. 聚合所有 issues（跨章 skill 产出的 + 每章 ai-validation 中的） ──
    all_issues: list[dict[str, Any]] = []
    for skill_res in (ending_res, foreshadow_res, arc_res, style_res):
        for iss in skill_res.get("issues") or []:
            iss = dict(iss)
            iss.setdefault("id", f"iss-{uuid.uuid4().hex[:12]}")
            iss.setdefault("createdAt", _now())
            iss.setdefault("createdBy", "qa-stage")
            all_issues.append(iss)

    # 每章 ai-validation 里 critical / must 的也带过来（终审视角下仍然是问题）
    for v in chapter_ai_validations:
        for iss in v.get("issues") or []:
            sev = iss.get("severity")
            if sev not in ("critical", "must"):
                continue  # should / nice 不向上累计，避免噪声
            iss = dict(iss)  # 不修改原 ref
            iss.setdefault("id", f"iss-{uuid.uuid4().hex[:12]}")
            iss.setdefault("createdAt", _now())
            iss.setdefault("createdBy", "qa-stage:from-chapter-ai-validation")
            all_issues.append(iss)

    if longform_pack and longform_pack.get("enabled") and not longform_pack.get("skipped"):
        for iss in collect_longform_issues(longform_pack):
            iss = dict(iss)
            iss.setdefault("id", f"iss-{uuid.uuid4().hex[:12]}")
            iss.setdefault("createdAt", _now())
            iss.setdefault("createdBy", "qa-stage:longform")
            all_issues.append(iss)

    # ── 4. 按 final-qa.rubric.md 8 维度算分 ──
    counts = _count_by_severity(all_issues)
    relation_issue_count = sum(
        1 for i in all_issues if i.get("category") == "relationship"
    )

    fact_consistency = _fact_consistency_score(counts["critical"], counts["must"])
    ending_closure = ending_res["score"]
    arc_landing = arc_res["score"]
    relation_evolution = _linear_from_zero(relation_issue_count, hard=3)
    foreshadow_payoff = foreshadow_res["score"]
    pacing_overall = _pacing_from_issues(all_issues)
    style_unity = style_res["score"]
    theme_expression = 0.85  # 静态占位；Phase 4 升级到 LLM 判断

    if longform_pack and longform_pack.get("enabled") and not longform_pack.get("skipped"):
        lf = longform_pack.get("skills") or {}
        if lf.get("offscreen"):
            fact_consistency = min(fact_consistency, float(lf["offscreen"]["score"]))
        if lf.get("chronology"):
            fact_consistency = min(fact_consistency, float(lf["chronology"]["score"]))
        if lf.get("arc"):
            arc_landing = min(arc_landing, float(lf["arc"]["score"]))
        if lf.get("subplot"):
            pacing_overall = min(pacing_overall, float(lf["subplot"]["score"]))
        if lf.get("death"):
            fact_consistency = min(fact_consistency, float(lf["death"]["score"]))
        if lf.get("travel"):
            fact_consistency = min(fact_consistency, float(lf["travel"]["score"]))
        if lf.get("drip"):
            pacing_overall = min(pacing_overall, float(lf["drip"]["score"]))
        if lf.get("length_balance"):
            pacing_overall = min(pacing_overall, float(lf["length_balance"]["score"]))
        if lf.get("decay"):
            relation_evolution = min(
                relation_evolution, float(lf["decay"]["score"]),
            )

    dimensions = {
        "全文事实一致": round(fact_consistency, 3),
        "结局可达性闭合": round(ending_closure, 3),
        "人物弧线落实": round(arc_landing, 3),
        "关系演化合理": round(relation_evolution, 3),
        "伏笔回收": round(foreshadow_payoff, 3),
        "整体节奏": round(pacing_overall, 3),
        "风格统一": round(style_unity, 3),
        "主题表达": round(theme_expression, 3),
    }
    weights = {
        "全文事实一致": 0.20,
        "结局可达性闭合": 0.15,
        "人物弧线落实": 0.15,
        "关系演化合理": 0.10,
        "伏笔回收": 0.10,
        "整体节奏": 0.10,
        "风格统一": 0.10,
        "主题表达": 0.10,
    }
    overall = sum(dimensions[k] * weights[k] for k in dimensions)
    overall = round(overall, 3)

    # ── 5. Gate 判定 ──
    threshold = _resolve_threshold(project)
    ending_done = bool((ending_res.get("stats") or {}).get("endingNodeCompleted"))
    fail_reasons: list[str] = []
    if counts["critical"] > 0:
        fail_reasons.append(f"critical 数 {counts['critical']} > 0")
    if overall < threshold:
        fail_reasons.append(f"overall {overall:.3f} < 阈值 {threshold:.2f}")
    if not ending_done:
        fail_reasons.append("结局节点未完成")
    passed = not fail_reasons

    # ── 6. nextAction 决策 + retryHint ──
    next_action: str
    retry_hint = ""
    if passed:
        next_action = "proceed"
    elif counts["critical"] > 0 or not ending_done:
        next_action = "escalate_to_hitl"
        retry_hint = (
            "存在 critical issue 或结局未闭合，自动重跑无法修复，请人工决定回到哪一章重写或调整 outline。"
        )
    else:
        next_action = "retry_same_stage"
        retry_hint = (
            f"overall 仅 {overall:.3f}（< {threshold:.2f}）。"
            "建议先对偏离章节跑 novel-cli revise，再回到 qa；或调低 NOVEL_QA_THRESHOLD。"
        )

    # ── 7. 落 GateDecision ──
    gate_id = f"gd-qa-{uuid.uuid4().hex[:8]}"
    gate: dict[str, Any] = {
        "id": gate_id,
        "projectId": project.id,
        "stage": "qa",
        "pass": passed,
        "score": {
            "overall": overall,
            "dimensions": dimensions,
            "rubricId": "final-qa",
        },
        "criticalCount": counts["critical"],
        "mustCount": counts["must"],
        "shouldCount": counts["should"],
        "niceCount": counts["nice"],
        "issues": all_issues[:256],  # schema 最大 256
        "retryHint": retry_hint or "",
        "forceHumanIfFailAgain": True,
        "retryCount": 0,
        "maxRetries": int(
            (project.raw.get("runtime") or {}).get("maxStageRetries", 1)
        ),
        "nextAction": next_action,
        "createdAt": _now(),
        "createdBy": "qa-stage",
        "notes": _build_notes(
            ending_res, foreshadow_res, arc_res, style_res,
            chapter_ai_validations=chapter_ai_validations,
            threshold=threshold,
            longform_pack=longform_pack,
        ),
    }

    # 3.C: LLM Director 覆写（占位；实装在下一步）
    if use_llm_director:
        gate = _apply_llm_director(gate, llm=llm, project=project, global_config=global_config)

    # 3.D: deep mode（占位；实装在下一步）
    if deep:
        gate = _apply_deep_check(
            gate, llm=llm, project=project, global_config=global_config,
            chapters=chapters, outline=outline, characters=characters,
        )

    # ── 8. 落盘 ──
    gate_path.write_text(json.dumps(gate, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(_to_markdown(
        gate, ending_res, foreshadow_res, arc_res, style_res,
        chapter_ai_validations=chapter_ai_validations,
        threshold=threshold,
        deep=deep, use_llm_director=use_llm_director,
        longform_pack=longform_pack, longform_llm=longform_llm,
    ), encoding="utf-8")

    # ── 9. 事件 ──
    append_event(
        project.project_root,
        kind="bible_revision",
        project_id=project.id,
        summary=(
            f"QA: 全文终审 {'通过' if passed else '未通过'}"
            f"（overall={overall:.3f}, critical={counts['critical']}, must={counts['must']}）"
        ),
        story_time="INIT",
        source_refs={
            "agentId": "qa-stage",
            "stageId": "qa",
            "gateDecisionId": gate_id,
        },
        tags=["qa", "pass" if passed else "fail"],
    )

    return gate


def _resolve_length_category(project: ProjectConfig) -> str:
    from ..skills.longform_extra import resolve_length_category

    return resolve_length_category(project.project_root, project.raw)


def _apply_longform_llm(
    longform_pack: dict[str, Any],
    *,
    llm: LLMClient,
    project: ProjectConfig,
    global_config: GlobalConfig,
    chapters: list[dict[str, Any]],
    length_category: str,
) -> dict[str, Any]:
    """程序化长篇报告基础上，LLM 仅追加 issues。"""
    from ..agents.longform_continuity_auditor import LongformContinuityAuditorAgent

    chapter_index = [
        {
            "id": c.get("id"),
            "index": c.get("index"),
            "title": c.get("title"),
            "storyTimeStart": c.get("storyTimeStart"),
            "storyTimeEnd": c.get("storyTimeEnd"),
            "subplotsTouched": c.get("subplotsTouched"),
        }
        for c in chapters
    ]
    ctx = AgentContext(
        project=project,
        global_config=global_config,
        llm=llm,
        extra={
            "lengthCategory": length_category,
            "skillReports": longform_pack.get("skills") or {},
            "chapterIndex": chapter_index,
        },
    )
    try:
        result = LongformContinuityAuditorAgent(ctx).run()
    except (LLMError, LLMSchemaError) as e:
        longform_pack = dict(longform_pack)
        longform_pack["llmNote"] = f"longform LLM 跳过：{type(e).__name__}"
        return longform_pack

    extra_issues = result.payload.get("issues") or []
    if extra_issues:
        longform_pack = dict(longform_pack)
        llm_bucket = dict(longform_pack.get("skills") or {})
        llm_bucket["llm_supplement"] = {
            "score": 1.0,
            "issues": extra_issues,
            "stats": {"added": len(extra_issues)},
        }
        longform_pack["skills"] = llm_bucket
        longform_pack["llmNote"] = f"LLM 追加 {len(extra_issues)} 条 issue"
    return longform_pack


# ────────────────────────────────────────────────────────────
# placeholders for 3.C / 3.D
# ────────────────────────────────────────────────────────────


def _apply_llm_director(
    gate: dict[str, Any],
    *,
    llm: LLMClient | None,
    project: ProjectConfig,
    global_config: GlobalConfig,
) -> dict[str, Any]:
    """调 Director Agent 覆写 nextAction / retryHint / forceHumanIfFailAgain + 追加 narrativeReason。

    LLM 不允许改 score / pass / issues 这类客观数据；任何篡改在 DirectorAgent.post_process
    里就被过滤掉了。LLM 失败时静默回退（保留程序化判官的草稿）。
    """
    if llm is None:
        gate["notes"] = (gate.get("notes") or "") + " | [LLM Director: no llm 客户端，跳过]"
        return gate

    # 延迟 import 避免循环
    from ..agents.director import DirectorAgent

    rubric_notes = (
        "rubric=final-qa；维度（权重）：全文事实一致(0.20) / 结局可达性闭合(0.15) / "
        "人物弧线落实(0.15) / 关系演化合理(0.10) / 伏笔回收(0.10) / 整体节奏(0.10) / "
        "风格统一(0.10) / 主题表达(0.10)。passThreshold 由 NOVEL_QA_THRESHOLD 控制"
        "（默认 0.80）。"
    )
    ctx = AgentContext(
        project=project, global_config=global_config, llm=llm,
        extra={
            "draftGate": gate,
            "rubricId": "final-qa",
            "rubricNotes": rubric_notes,
            "previousDecisionsSummary": "暂未查询历史 GateDecision 链（MVP）",
        },
    )

    try:
        result = DirectorAgent(ctx).run()
    except (LLMError, LLMSchemaError) as e:
        gate["notes"] = (
            (gate.get("notes") or "")
            + f" | [LLM Director 调用失败：{type(e).__name__}，已回退到程序化判官]"
        )
        return gate

    override = result.payload or {}

    # 安全覆写：critical>0 时绝不允许 proceed（即便 LLM 想跳过）
    new_action = override.get("nextAction")
    if new_action == "proceed" and gate.get("criticalCount", 0) > 0:
        new_action = "escalate_to_hitl"

    if new_action:
        gate["nextAction"] = new_action
    if override.get("retryHint"):
        gate["retryHint"] = override["retryHint"]
    if isinstance(override.get("forceHumanIfFailAgain"), bool):
        gate["forceHumanIfFailAgain"] = override["forceHumanIfFailAgain"]
    if override.get("narrativeReason"):
        old = (gate.get("notes") or "").strip()
        nr = override["narrativeReason"].strip()
        joiner = "\n\n--- LLM Director · narrativeReason ---\n"
        gate["notes"] = (old + joiner + nr)[:2048]

    return gate


def _apply_deep_check(
    gate: dict[str, Any],
    *,
    llm: LLMClient | None,
    project: ProjectConfig,
    global_config: GlobalConfig,
    chapters: list[dict[str, Any]],
    outline: dict[str, Any],
    characters: list[dict[str, Any]],
) -> dict[str, Any]:
    """跑一次全文 LLM 跨章一致性审计，把 issues 合并到 gate.issues 里。

    成本控制：只调一次 large-tier；不重跑单章 ContinuityChecker / StyleAuditor
    （那是 ai-validation 阶段的事，重跑就是浪费）。

    LLM 失败时静默回退（保留程序化判官的草稿，不影响 pass/score）。
    """
    if llm is None:
        gate["notes"] = (gate.get("notes") or "") + " | [Deep mode: no llm 客户端，跳过]"
        return gate

    # 延迟 import 避免循环
    from ..agents.cross_chapter_auditor import CrossChapterAuditorAgent

    # 构造章节摘要（每章取 manuscript/<ch>.md 的前 800 字 + 后 400 字）
    chapter_digests = _build_chapter_digests(project, chapters)
    outline_digest = _build_outline_digest(outline)
    character_digests = _build_character_digests(characters)

    ctx = AgentContext(
        project=project, global_config=global_config, llm=llm,
        extra={
            "chapterDigests": chapter_digests,
            "outlineDigest": outline_digest,
            "characterDigests": character_digests,
        },
    )
    try:
        result = CrossChapterAuditorAgent(ctx).run()
    except (LLMError, LLMSchemaError) as e:
        gate["notes"] = (
            (gate.get("notes") or "")
            + f" | [Deep audit 失败：{type(e).__name__}，已回退到程序化判官]"
        )
        return gate

    new_issues = result.payload.get("issues") or []
    if not new_issues:
        gate["notes"] = (gate.get("notes") or "") + " | [Deep audit: 全文无跨章问题]"
        return gate

    # 合并到 gate.issues 之前，重新计数 + 重新打分
    gate_issues = list(gate.get("issues") or [])
    gate_issues.extend(new_issues)
    gate_issues = gate_issues[:256]  # schema 限制
    gate["issues"] = gate_issues

    # 重算 critical / must / should / nice
    counts = _count_by_severity(gate_issues)
    gate["criticalCount"] = counts["critical"]
    gate["mustCount"] = counts["must"]
    gate["shouldCount"] = counts["should"]
    gate["niceCount"] = counts["nice"]

    # 重新评 "全文事实一致" 维度（其他维度数据源没变）
    dims = gate["score"]["dimensions"]
    dims["全文事实一致"] = round(_fact_consistency_score(counts["critical"], counts["must"]), 3)
    # 重算 overall（用原权重）
    weights = {
        "全文事实一致": 0.20, "结局可达性闭合": 0.15, "人物弧线落实": 0.15,
        "关系演化合理": 0.10, "伏笔回收": 0.10, "整体节奏": 0.10,
        "风格统一": 0.10, "主题表达": 0.10,
    }
    gate["score"]["overall"] = round(
        sum(dims.get(k, 0) * w for k, w in weights.items()), 3,
    )

    # critical>0 时强制 pass=False
    threshold = _resolve_threshold(project)
    if counts["critical"] > 0:
        gate["pass"] = False
        gate["nextAction"] = "escalate_to_hitl"
    elif gate["score"]["overall"] < threshold:
        gate["pass"] = False
        if gate["nextAction"] == "proceed":
            gate["nextAction"] = "retry_same_stage"

    gate["notes"] = (
        (gate.get("notes") or "")
        + f" | [Deep audit: 追加 {len(new_issues)} 条跨章 issue]"
    )
    return gate


# ────────────────────────────────────────────────────────────
# deep mode helpers
# ────────────────────────────────────────────────────────────


def _build_chapter_digests(
    project: ProjectConfig, chapters: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """每章取 manuscript/<ch>.md 的前 800 字 + 后 400 字作为摘要。

    如果 chapter 未 PERSISTED（manuscript 没文件），退而从 drafts/<ch>/scene-*.json 拼。
    """
    digests = []
    for ch in chapters:
        cid = ch.get("id", "")
        title = ch.get("title", "")
        summary = ch.get("summary", "")
        wc = 0
        head, tail = "", ""

        ms_md = project.project_root / "manuscript" / f"{cid}.md"
        ms_meta = project.project_root / "manuscript" / f"{cid}.meta.json"
        if ms_md.exists():
            text = ms_md.read_text(encoding="utf-8")
            # 去掉 frontmatter
            if text.startswith("---"):
                end = text.find("\n---", 4)
                if end > 0:
                    text = text[end + 4:].strip()
            head = text[:800]
            tail = text[-400:] if len(text) > 1200 else ""
            if ms_meta.exists():
                try:
                    meta = json.loads(ms_meta.read_text(encoding="utf-8"))
                    wc = int(meta.get("wordCount", 0))
                except (OSError, json.JSONDecodeError, ValueError):
                    wc = len(text)
            else:
                wc = len(text)
        else:
            # 从 drafts 退化拼接
            drafts_dir = project.project_root / "drafts" / cid
            if drafts_dir.exists():
                scenes_text: list[str] = []
                for f in sorted(drafts_dir.glob("scene-*.json")):
                    try:
                        d = json.loads(f.read_text(encoding="utf-8"))
                        scenes_text.append(d.get("body", ""))
                        wc += int(d.get("wordCount") or 0)
                    except (OSError, json.JSONDecodeError):
                        continue
                text = "\n\n".join(scenes_text)
                head = text[:800]
                tail = text[-400:] if len(text) > 1200 else ""

        digests.append({
            "id": cid, "title": title, "index": ch.get("index"),
            "status": ch.get("status"), "wordCount": wc,
            "outlineSummary": summary,
            "head": head, "tail": tail,
        })
    return digests


def _build_outline_digest(outline: dict[str, Any]) -> dict[str, Any]:
    """outline 取 ending + acceptableOpenHooks + 主要 nodes（最多 10 个）。"""
    nodes = (outline.get("nodes") or outline.get("plotPoints") or [])[:10]
    return {
        "ending": outline.get("ending") or {},
        "acceptableOpenHooks": outline.get("acceptableOpenHooks") or [],
        "majorNodes": [
            {
                "id": n.get("id"), "kind": n.get("kind"),
                "summary": (n.get("summary") or "")[:200],
                "isKeyNode": n.get("isKeyNode") or n.get("keyNode") or False,
            }
            for n in nodes
        ],
    }


def _build_character_digests(characters: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """每个角色取 id / name / role / arc / goals 主要字段。"""
    digests = []
    for c in characters[:8]:  # 最多 8 个主角，避免输入爆掉
        mods = c.get("modules") or {}
        arc = mods.get("arc") if isinstance(mods, dict) else None
        digests.append({
            "id": c.get("id"), "name": c.get("name"),
            "role": c.get("role") or c.get("kind"),
            "ageStage": c.get("ageStage"),
            "arc": arc,
            "goals": [
                {"id": g.get("id"), "kind": g.get("kind"), "description": g.get("description")}
                for g in (c.get("goals") or [])[:5]
            ],
        })
    return digests


# ────────────────────────────────────────────────────────────
# helpers
# ────────────────────────────────────────────────────────────


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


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


def _load_characters(chars_dir: Path) -> list[dict[str, Any]]:
    if not chars_dir.exists():
        return []
    out: list[dict[str, Any]] = []
    for p in sorted(chars_dir.glob("*.json")):
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return out


def _count_by_severity(issues: list[dict[str, Any]]) -> dict[str, int]:
    """统计四级严重程度。注意 spec 把 info/nice 都算到 nice 桶。"""
    c = {"critical": 0, "must": 0, "should": 0, "nice": 0}
    for iss in issues:
        s = iss.get("severity") or ""
        if s == "critical":
            c["critical"] += 1
        elif s == "must":
            c["must"] += 1
        elif s == "should":
            c["should"] += 1
        else:
            c["nice"] += 1
    return c


def _fact_consistency_score(critical: int, must: int) -> float:
    """全文事实一致：critical 一次性扣 0.5；must 每条扣 0.1，最低 0。"""
    if critical > 0:
        return max(0.0, 0.5 - 0.1 * must - 0.1 * (critical - 1))
    return max(0.0, 1.0 - 0.1 * must)


def _linear_from_zero(count: int, *, hard: int) -> float:
    """count=0 → 1.0；count≥hard → 0.0；线性映射中间。"""
    if count <= 0:
        return 1.0
    if count >= hard:
        return 0.0
    return round(1.0 - count / hard, 3)


def _pacing_from_issues(issues: list[dict[str, Any]]) -> float:
    """从节奏类 issues 反推全文节奏分。

    每条 should/pacing 扣 0.05，每条 must/pacing 扣 0.10，最低 0.4（避免完全坍塌）。
    """
    pen = 0.0
    for iss in issues:
        if iss.get("category") != "pacing":
            continue
        sev = iss.get("severity")
        if sev == "must":
            pen += 0.10
        elif sev == "should":
            pen += 0.05
    return max(0.4, round(1.0 - pen, 3))


def _resolve_threshold(project: ProjectConfig) -> float:
    """qa 通过阈值：.env NOVEL_QA_THRESHOLD > project.json.runtime.qaThreshold > 0.80"""
    env_val = os.environ.get("NOVEL_QA_THRESHOLD")
    if env_val:
        try:
            return max(0.0, min(1.0, float(env_val)))
        except ValueError:
            pass
    proj_val = (project.raw.get("runtime") or {}).get("qaThreshold")
    if isinstance(proj_val, (int, float)):
        return max(0.0, min(1.0, float(proj_val)))
    return 0.80


def _build_notes(
    ending_res: dict[str, Any],
    foreshadow_res: dict[str, Any],
    arc_res: dict[str, Any],
    style_res: dict[str, Any],
    *,
    chapter_ai_validations: list[dict[str, Any]],
    threshold: float,
    longform_pack: dict[str, Any] | None = None,
) -> str:
    parts = [
        f"chapters scanned: {len(chapter_ai_validations)}",
        f"threshold: {threshold:.2f}",
        f"ending: nodeId={ending_res['stats'].get('endingNodeId')} "
        f"completed={ending_res['stats'].get('endingNodeCompleted')} "
        f"keyNodes={ending_res['stats'].get('keyNodesCompleted')}/{ending_res['stats'].get('keyNodesTotal')}",
        f"foreshadows: opened={foreshadow_res['stats'].get('opened')} "
        f"closed={foreshadow_res['stats'].get('closed')} "
        f"unclosed={foreshadow_res['stats'].get('unclosedBlacklist')}",
        f"arc: protag={arc_res['stats'].get('protagCount')} "
        f"cold={len(arc_res['stats'].get('coldIds', []))}",
        f"style stdev: {style_res['stats'].get('stdev')}",
    ]
    if longform_pack and longform_pack.get("enabled"):
        lf = longform_pack.get("skills") or {}
        parts.append(
            "longform: on"
            f" offscreen={lf.get('offscreen', {}).get('score')}"
            f" chronology={lf.get('chronology', {}).get('score')}"
            f" subplot={lf.get('subplot', {}).get('score')}"
            f" arc={lf.get('arc', {}).get('score')}"
        )
        if longform_pack.get("llmNote"):
            parts.append(str(longform_pack["llmNote"]))
    return " | ".join(parts)[:2048]


def _to_markdown(
    gate: dict[str, Any],
    ending_res: dict[str, Any],
    foreshadow_res: dict[str, Any],
    arc_res: dict[str, Any],
    style_res: dict[str, Any],
    *,
    chapter_ai_validations: list[dict[str, Any]],
    threshold: float,
    deep: bool,
    use_llm_director: bool,
    longform_pack: dict[str, Any] | None = None,
    longform_llm: bool = False,
) -> str:
    status = "✓ 通过" if gate["pass"] else "✗ 未通过"
    lines: list[str] = [
        "# Final QA Report",
        "",
        f"- 状态：**{status}**",
        f"- overall：**{gate['score']['overall']:.3f}**（阈值 {threshold:.2f}）",
        f"- 严重度计数：critical={gate['criticalCount']}, must={gate['mustCount']}, "
        f"should={gate['shouldCount']}, nice={gate['niceCount']}",
        f"- nextAction：`{gate['nextAction']}`",
        f"- deep 模式：{'on' if deep else 'off'}；LLM Director：{'on' if use_llm_director else 'off'}",
        f"- 长篇 longform：{'on' if (longform_pack and longform_pack.get('enabled')) else 'off'}"
        f"（LLM 补漏：{'on' if longform_llm else 'off'}）",
        "",
        "## 各维度评分",
        "",
        "| 维度 | 权重 | 得分 |",
        "| --- | ---: | ---: |",
    ]
    weights_show = {
        "全文事实一致": 0.20, "结局可达性闭合": 0.15, "人物弧线落实": 0.15,
        "关系演化合理": 0.10, "伏笔回收": 0.10, "整体节奏": 0.10,
        "风格统一": 0.10, "主题表达": 0.10,
    }
    for k, w in weights_show.items():
        lines.append(f"| {k} | {w:.2f} | {gate['score']['dimensions'].get(k, 0):.3f} |")
    lines.append("")

    # ── 结局闭合 ──
    es = ending_res["stats"]
    lines.extend([
        "## 结局闭合",
        "",
        f"- ending.nodeId：`{es.get('endingNodeId')}`，"
        f"完成：**{'是' if es.get('endingNodeCompleted') else '否'}**",
        f"- 关键节点：{es.get('keyNodesCompleted')}/{es.get('keyNodesTotal')} 完成",
        f"- 角色 endStates：{es.get('endStatesTotal') - es.get('endStatesMissing')}"
        f"/{es.get('endStatesTotal')} 对得上 bible",
        "",
    ])

    # ── 伏笔回收 ──
    fs = foreshadow_res["stats"]
    lines.extend([
        "## 伏笔回收",
        "",
        f"- opened={fs.get('opened')} closed={fs.get('closed')} "
        f"acceptableOpen={fs.get('acceptableOpen')} unclosedBlacklist={fs.get('unclosedBlacklist')}",
        "",
    ])

    # ── 角色弧线 ──
    arcs = arc_res["stats"]
    cold_ids = arcs.get("coldIds") or []
    lines.extend([
        "## 角色弧线",
        "",
        f"- 主要角色：{arcs.get('protagCount')}；"
        f"未被任何弧线事件触达：{len(cold_ids)}{('（' + ', '.join(cold_ids) + '）') if cold_ids else ''}",
        "",
    ])

    # ── 风格统一 ──
    sty = style_res["stats"]
    lines.append("## 风格统一")
    lines.append("")
    lines.append(
        f"- 章节数：{sty.get('chapterCount')}；stdev={sty.get('stdev')}（阈值 {sty.get('thresholdStdev')}）"
    )
    for cid, m in sty.get("perChapterMean", []):
        lines.append(f"  - `{cid}` 风格 overall：{m}")
    lines.append("")

    if longform_pack and longform_pack.get("enabled") and not longform_pack.get("skipped"):
        lines.append("## 长篇一致性（longform）")
        lines.append("")
        for name, res in (longform_pack.get("skills") or {}).items():
            if name == "llm_supplement":
                continue
            lines.append(
                f"- **{name}**：score={res.get('score')}，issues={len(res.get('issues') or [])}"
            )
        lines.append("")

    # ── Issues ──
    issues = gate.get("issues") or []
    if issues:
        lines.append("## Issues 详情")
        lines.append("")
        for iss in issues:
            sev = iss.get("severity", "?")
            cat = iss.get("category", "?")
            rid = iss.get("ruleId", "?")
            loc = (iss.get("location") or {}).get("ref", "?")
            msg = iss.get("message", "")
            lines.append(f"- **[{sev}/{cat}]** `{rid}` @ `{loc}` — {msg}")
            if iss.get("suggestion"):
                lines.append(f"  - 建议：{iss['suggestion']}")
    else:
        lines.append("## Issues 详情")
        lines.append("")
        lines.append("无。")

    if gate.get("retryHint"):
        lines.append("")
        lines.append(f"---\n\n**retryHint**：{gate['retryHint']}")

    return "\n".join(lines) + "\n"
