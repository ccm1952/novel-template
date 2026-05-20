# 该文件由 Cursor 自动生成
"""Stage 3.6: Review（HITL）。

三种模式：
- repl：阻塞式 REPL，循环显示 issue + 接收人类指令
- editor：生成 review-form.md，调起 $EDITOR；用户保存退出后立刻解析
- stop-resume：生成 review-form.md 后立刻退出；用户改完后用 --resume 触发解析

落盘：
- reviews/<chapter_id>/<session_id>.json   ReviewSession（状态机日志）
- reviews/<chapter_id>/review-form.md       editor / stop-resume 模式的模板（人可读 + 解析）
- reviews/<chapter_id>/<rb-id>.json         RevisionBrief（仅 request_revision 时产出）

事件：
- bible_revision：summary 记录决策结果（accept / request_revision / abort）

依赖：
- drafts/<chapter_id>/ai-validation.json    必须先跑 validate-chapter
- drafts/<chapter_id>/scene-*.json          至少一个场景草稿

注意：本 stage 仅产 RevisionBrief，不自动调 Reviser。Reviser 在 2.F 实装；
当 overallIntent=request_revision 时，session.state=HUMAN_REQUESTED_REVISION，等下个命令推进。
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..config import GlobalConfig, ProjectConfig
from ..errors import StageError
from ..events import append_event
from ..validators import validate_against
from . import _chapter_state as cs
from . import _session as session_mod
from .review_form import (
    OVERALL_INTENT_VALUES,
    parse_review_form,
    read_review_form,
    render_review_form,
    write_review_form,
)

# ─── 准备：加载 gate + drafts ────────────────────────────────


def _load_context(project: ProjectConfig, chapter_id: str) -> tuple[dict[str, Any], list[dict[str, Any]], Path]:
    drafts_dir = project.project_root / "drafts" / chapter_id
    if not drafts_dir.exists():
        raise StageError(f"{drafts_dir} 不存在，请先跑 novel-cli chapter / validate-chapter。")
    gate_path = drafts_dir / "ai-validation.json"
    if not gate_path.exists():
        raise StageError(
            f"{gate_path.name} 不存在，请先跑 novel-cli validate-chapter {project.id} {chapter_id}。"
        )
    gate = json.loads(gate_path.read_text(encoding="utf-8"))
    scenes = []
    for f in sorted(drafts_dir.glob("scene-*.json")):
        scenes.append(json.loads(f.read_text(encoding="utf-8")))
    if not scenes:
        raise StageError(f"{drafts_dir} 没有 scene-*.json。")
    return gate, scenes, drafts_dir


def _reviews_dir(project: ProjectConfig, chapter_id: str) -> Path:
    p = project.project_root / "reviews" / chapter_id
    p.mkdir(parents=True, exist_ok=True)
    return p


# ─── 弧线推进事件（结局章 accept 触发）─────────────────────────


def _emit_arc_events_if_ending(
    *,
    project: ProjectConfig,
    chapter_id: str,
    chapter_obj: dict[str, Any],
    session_id: str,
    author: str,
) -> int:
    """若本章是「结局章」，按 outline.ending.characterEndStates 给每个在场主角发一条
    character_attribute_change，物化 characters/<cid>/finalState。

    判定「结局章」= chapter.outlineNodeIds 含 outline.ending.nodeId。

    与 backfill-stage 行为对称（同 kind、同 consequences 结构、同 sourceRefs.characterId
    入口）；backfill 的 arc_progress 判定按 sourceRefs.characterId 在 arc_kinds 里
    出现过即视为已物化，因此 review 发了之后 backfill 会幂等跳过。

    Returns: emit 的事件条数（0 = 非结局章 / outline.ending 缺失 / 无匹配角色）。
    """
    outline_path = project.project_root / "bible" / "outline.json"
    if not outline_path.exists():
        return 0
    try:
        outline = json.loads(outline_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return 0

    ending = outline.get("ending") or {}
    ending_node_id = ending.get("nodeId")
    end_states = ending.get("characterEndStates") or []
    if not ending_node_id or not end_states:
        return 0

    chapter_node_ids = set(chapter_obj.get("outlineNodeIds") or [])
    if ending_node_id not in chapter_node_ids:
        return 0

    participant_ids = set(chapter_obj.get("participantIds") or [])
    char_path = project.project_root / "bible" / "characters"
    name_by_id: dict[str, str] = {}
    if char_path.exists():
        for f in char_path.glob("ch-*.json"):
            try:
                c = json.loads(f.read_text(encoding="utf-8"))
                cid = c.get("id")
                if cid:
                    name_by_id[cid] = c.get("name") or cid
            except json.JSONDecodeError:
                continue

    emitted = 0
    for es in end_states:
        cid = es.get("characterId")
        if not cid or cid not in participant_ids:
            # D1：只对结局章 participants 中的角色发；其余让 backfill 兜底
            continue
        end_desc = es.get("endState") or "（无 ending 描述）"
        goal_status = es.get("primaryGoalStatus")
        wealth_level = es.get("wealthLevel")
        value: dict[str, Any] = {"endState": end_desc[:512]}
        if goal_status is not None:
            value["primaryGoalStatus"] = goal_status
        if wealth_level is not None:
            value["wealthLevel"] = wealth_level
        consequences = [
            {"op": "merge", "path": f"characters/{cid}/finalState", "value": value},
        ]
        append_event(
            project.project_root,
            kind="character_attribute_change",
            project_id=project.id,
            summary=(
                f"弧线终态：角色 `{name_by_id.get(cid, cid)}` 在 `{chapter_id}` 达到结局态："
                f"{end_desc[:80]}{'…' if len(end_desc) > 80 else ''}"
            ),
            story_time=chapter_obj.get("storyTimeEnd") or "INIT",
            consequences=consequences,
            source_refs={
                "agentId": "reviewer-liaison",
                "stageId": "hitl",
                "chapterId": chapter_id,
                "characterId": cid,
                "reviewSessionId": session_id,
            },
            participants=[cid],
            tags=["arc-progress", "ending", chapter_id],
        )
        emitted += 1
    return emitted


# ─── 完成态：把 (intent, note) → session/brief 落盘 ──────────


def _finalize(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    chapter_id: str,
    session: dict[str, Any],
    gate: dict[str, Any],
    overall_intent: str,
    global_note: str,
    author: str,
    session_path: Path,
    reviews_dir: Path,
) -> dict[str, Any]:
    """根据 overallIntent 收尾：更新 session、产 RevisionBrief（如需）、写事件。"""
    if overall_intent not in OVERALL_INTENT_VALUES:
        raise StageError(f"无效的 overallIntent: {overall_intent}")

    kind = overall_intent
    session_mod.apply_human_action(
        session, kind=kind, author=author, free_text=global_note,
    )

    summary_extra = ""
    brief: dict[str, Any] | None = None
    if kind == "request_revision":
        brief = session_mod.issues_to_revision_brief(
            project_id=project.id,
            chapter_id=chapter_id,
            issues=gate.get("issues") or [],
            raw_text=global_note,
            global_note=global_note,
            author=author,
            overall_intent="minor_fix",  # MVP：默认 minor_fix；后续可让用户在 form 里二选一 minor/rewrite
        )
        # schema 校验
        errs = validate_against(brief, "RevisionBrief", global_config.schemas_dir)
        if errs:
            raise StageError(
                "生成的 RevisionBrief 不符合 schema：" + "; ".join(errs[:5])
            )
        brief_path = reviews_dir / f"{brief['id']}.json"
        brief_path.write_text(json.dumps(brief, ensure_ascii=False, indent=2), encoding="utf-8")
        session["revisionBriefs"].append(brief["id"])
        summary_extra = f"，brief={brief['id']}，{len(brief['items'])} 个修订项"

    # ReviewSession schema 校验
    errs = validate_against(session, "ReviewSession", global_config.schemas_dir)
    if errs:
        # 不阻断（session 比 brief 更宽松），但要提示
        session["notes"] = (session.get("notes", "") + " | schema_warn=" + "; ".join(errs[:3]))[:2048]
    session_mod.save_session(session_path, session)

    append_event(
        project.project_root,
        kind="bible_revision",
        project_id=project.id,
        summary=f"HITL Review：{chapter_id} {_zh(kind)}{summary_extra}（session={session['id']}）",
        story_time="INIT",
        source_refs={
            "agentId": "reviewer-liaison",
            "stageId": "hitl",
            "chapterId": chapter_id,
            "reviewSessionId": session["id"],
            "humanActionKind": kind,
        },
        tags=["review", chapter_id, kind],
    )

    # 状态推进 + chapter_confirmed 事件（仅 accept 触发）
    if kind == "accept":
        cs.safe_set_status(
            project.project_root, chapter_id, "CONFIRMED",
            review_session_id=session["id"],
        )
        # spec/schemas/Event.schema.json 里有专门的 chapter_confirmed kind，正好用上。
        # consequences 走顶层 path（completedChapterIds / completedOutlineNodeIds），
        # 推进 snapshot，让跨章 skill（qa）不再依赖 backfill 兜底。
        chapter_obj = cs.get_chapter(project.project_root, chapter_id) or {}
        outline_node_ids = chapter_obj.get("outlineNodeIds") or []
        participant_ids = chapter_obj.get("participantIds") or []
        consequences: list[dict[str, Any]] = [
            {"op": "add", "path": "completedChapterIds", "value": chapter_id},
        ]
        for nid in outline_node_ids:
            consequences.append(
                {"op": "add", "path": "completedOutlineNodeIds", "value": nid}
            )
        append_event(
            project.project_root,
            kind="chapter_confirmed",
            project_id=project.id,
            summary=f"章节确认：{chapter_id} 通过人工 review（session={session['id']}，by {author}）",
            story_time=chapter_obj.get("storyTimeEnd") or "INIT",
            consequences=consequences,
            source_refs={
                "agentId": "reviewer-liaison",
                "stageId": "hitl",
                "chapterId": chapter_id,
                "reviewSessionId": session["id"],
            },
            participants=participant_ids,
            tags=["chapter_confirmed", chapter_id, "milestone"],
        )
        # 3.4：结局章 accept 自动 emit 弧线终态事件（character_attribute_change × N）
        # 让 qa 的 check_arc_progress_global 拿到推进证据；非结局章 / outline.ending
        # 缺失时静默跳过，回退给 backfill-events 兜底。
        _emit_arc_events_if_ending(
            project=project,
            chapter_id=chapter_id,
            chapter_obj=chapter_obj,
            session_id=session["id"],
            author=author,
        )
    elif kind == "request_revision":
        cs.safe_set_status(
            project.project_root, chapter_id, "HUMAN_REQUESTED_REVISION",
            review_session_id=session["id"],
        )
    elif kind == "abort":
        cs.safe_set_status(
            project.project_root, chapter_id, "ESCALATED_TO_HUMAN",
            review_session_id=session["id"],
            note_append=f"aborted: {global_note[:200]}" if global_note else "aborted",
        )

    return {
        "session": session,
        "brief": brief,
        "kind": kind,
    }


def _zh(kind: str) -> str:
    return {
        "accept": "通过",
        "request_revision": "要求修订",
        "abort": "放弃",
        "discuss": "讨论",
    }.get(kind, kind)


# ─── Mode A: REPL ────────────────────────────────────────────


def run_repl(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    chapter_id: str,
    author: str = "human",
    io_in: Callable[[str], str] | None = None,
    io_out: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """REPL 模式：阻塞循环，让用户输入命令。

    io_in / io_out 注入用于单测；生产环境用 input / print。
    """
    inp = io_in or input
    out = io_out or (lambda s: print(s))

    gate, scenes, _drafts_dir = _load_context(project, chapter_id)
    reviews_dir = _reviews_dir(project, chapter_id)

    session = session_mod.new_session(
        project_id=project.id,
        chapter_id=chapter_id,
        initial_message=f"AI Validation 报告已就绪，等待人工 review。pass={gate.get('pass')}",
        initial_issue_ids=[i.get("id") for i in (gate.get("issues") or []) if i.get("id")],
        initial_gate_id=gate.get("id"),
        initial_draft_ids=[s.get("id") for s in scenes],
    )
    session_path = reviews_dir / f"{session['id']}.json"

    _print_brief_header(out, chapter_id, gate, scenes)
    out("")
    out("可用命令：")
    out("  show / s        重新显示自检结果")
    out("  scenes          列出场景与字数")
    out("  accept / a      ✓ 接受当前草稿（CONFIRMED）")
    out("  revise / r      要求修订（HUMAN_REQUESTED_REVISION），随后输入备注")
    out("  abort           放弃本章")
    out("  quit / q        保存当前进度并退出（state=AWAITING_HUMAN）")
    out("")

    while True:
        try:
            line = inp("review> ").strip()
        except (EOFError, KeyboardInterrupt):
            out("\n（已退出，state=AWAITING_HUMAN，可后续 --resume 继续）")
            session_mod.save_session(session_path, session)
            return {"session": session, "brief": None, "kind": "interrupted"}

        if not line:
            continue
        cmd = line.lower().split()[0]

        if cmd in ("show", "s"):
            _print_brief_header(out, chapter_id, gate, scenes)
            continue
        if cmd == "scenes":
            for s in scenes:
                out(f"  {s.get('id')}  {s.get('wordCount',0)} 字  beat={s.get('beatId')}  pov={s.get('pov')}")
            continue

        if cmd in ("accept", "a"):
            note = inp("可选备注（直接回车跳过）: ").strip()
            return _finalize(
                project=project, global_config=global_config, chapter_id=chapter_id,
                session=session, gate=gate, overall_intent="accept",
                global_note=note, author=author,
                session_path=session_path, reviews_dir=reviews_dir,
            )

        if cmd in ("revise", "r"):
            out("请简述修订方向（回车确认；这段会写入 RevisionBrief.globalNote 与 rawText）：")
            note = inp("> ").strip()
            if not note:
                out("[红] 备注必填（用于让 Reviser 理解你的意图）。取消，请重新输入命令。")
                continue
            return _finalize(
                project=project, global_config=global_config, chapter_id=chapter_id,
                session=session, gate=gate, overall_intent="request_revision",
                global_note=note, author=author,
                session_path=session_path, reviews_dir=reviews_dir,
            )

        if cmd == "abort":
            reason = inp("放弃原因（必填）: ").strip()
            if not reason:
                out("[红] 必须填写原因。已取消。")
                continue
            return _finalize(
                project=project, global_config=global_config, chapter_id=chapter_id,
                session=session, gate=gate, overall_intent="abort",
                global_note=reason, author=author,
                session_path=session_path, reviews_dir=reviews_dir,
            )

        if cmd in ("quit", "q", "exit"):
            session_mod.save_session(session_path, session)
            out(f"（已保存 {session_path}，state=AWAITING_HUMAN）")
            return {"session": session, "brief": None, "kind": "quit"}

        out(f"未知命令：{line}。输入 show / accept / revise / abort / quit。")


def _print_brief_header(out, chapter_id: str, gate: dict[str, Any], scenes: list[dict[str, Any]]) -> None:
    out(f"\n══════ {chapter_id} 审稿 ══════")
    out(f"  状态: {'✓ AI 通过' if gate.get('pass') else '✗ AI 未通过'}   "
        f"critical={gate.get('criticalCount',0)} must={gate.get('mustCount',0)} "
        f"should={gate.get('shouldCount',0)} nice={gate.get('niceCount',0)}")
    score = (gate.get("score") or {}).get("overall")
    out(f"  风格综合分: {score:.2f}" if isinstance(score, (int, float)) else "  风格综合分: n/a")
    out(f"  场景: {len(scenes)} 个   总字数: {sum(s.get('wordCount',0) for s in scenes)}")
    issues = gate.get("issues") or []
    crits = [i for i in issues if i.get("severity") == "critical"]
    musts = [i for i in issues if i.get("severity") == "must"]
    if crits:
        out("\n  [critical]")
        for it in crits:
            loc = it.get("location") or {}
            out(f"    - {it.get('ruleId')} @ {loc.get('ref','?')}: {(it.get('message') or '').strip()[:120]}")
    if musts:
        out("\n  [must]")
        for it in musts:
            loc = it.get("location") or {}
            out(f"    - {it.get('ruleId')} @ {loc.get('ref','?')}: {(it.get('message') or '').strip()[:120]}")


# ─── Mode B: editor ──────────────────────────────────────────


def run_editor(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    chapter_id: str,
    author: str = "human",
    editor_cmd: str | None = None,
) -> dict[str, Any]:
    """editor 模式：生成 review-form.md → 启动 $EDITOR → 保存退出后解析。"""
    gate, scenes, _drafts_dir = _load_context(project, chapter_id)
    reviews_dir = _reviews_dir(project, chapter_id)

    form_path = reviews_dir / "review-form.md"
    form_text = render_review_form(
        project_id=project.id, chapter_id=chapter_id,
        gate=gate, scene_drafts=scenes,
    )
    write_review_form(form_path, form_text)

    editor = editor_cmd or os.environ.get("EDITOR") or os.environ.get("VISUAL")
    if not editor:
        raise StageError(
            "未设置 $EDITOR / $VISUAL 环境变量。"
            "请设置（如 export EDITOR=vim），或改用 --mode stop-resume。"
        )

    # 调用 editor 并阻塞直到退出
    parts = shlex.split(editor) + [str(form_path)]
    proc = subprocess.run(parts)
    if proc.returncode != 0:
        raise StageError(f"$EDITOR 退出码 {proc.returncode}，已取消审稿。")

    # 解析
    return _resume_from_form(
        project=project, global_config=global_config, chapter_id=chapter_id,
        author=author, gate=gate, scenes=scenes, reviews_dir=reviews_dir,
        form_path=form_path,
    )


# ─── Mode C: stop-resume ─────────────────────────────────────


def run_stop(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    chapter_id: str,
) -> dict[str, Any]:
    """stop 模式：只写 review-form.md，立即退出，等用户改完后 --resume。"""
    gate, scenes, _drafts_dir = _load_context(project, chapter_id)
    reviews_dir = _reviews_dir(project, chapter_id)

    form_path = reviews_dir / "review-form.md"
    form_text = render_review_form(
        project_id=project.id, chapter_id=chapter_id,
        gate=gate, scene_drafts=scenes,
    )
    write_review_form(form_path, form_text)

    return {"session": None, "brief": None, "kind": "form_written", "form_path": form_path}


def run_resume(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    chapter_id: str,
    author: str = "human",
) -> dict[str, Any]:
    """resume 模式：从 review-form.md 解析人类决策，落盘 session + brief。"""
    gate, scenes, _drafts_dir = _load_context(project, chapter_id)
    reviews_dir = _reviews_dir(project, chapter_id)
    form_path = reviews_dir / "review-form.md"
    if not form_path.exists():
        raise StageError(
            f"{form_path} 不存在。请先跑 novel-cli review {project.id} {chapter_id} --mode stop-resume 生成模板。"
        )
    return _resume_from_form(
        project=project, global_config=global_config, chapter_id=chapter_id,
        author=author, gate=gate, scenes=scenes, reviews_dir=reviews_dir,
        form_path=form_path,
    )


def _resume_from_form(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    chapter_id: str,
    author: str,
    gate: dict[str, Any],
    scenes: list[dict[str, Any]],
    reviews_dir: Path,
    form_path: Path,
) -> dict[str, Any]:
    text = read_review_form(form_path)
    parsed = parse_review_form(text)

    session = session_mod.new_session(
        project_id=project.id,
        chapter_id=chapter_id,
        initial_issue_ids=[i.get("id") for i in (gate.get("issues") or []) if i.get("id")],
        initial_gate_id=gate.get("id"),
        initial_draft_ids=[s.get("id") for s in scenes],
        initial_message=f"通过 review-form.md 收到人类决策：{parsed['overallIntent']}",
    )
    session_path = reviews_dir / f"{session['id']}.json"
    return _finalize(
        project=project, global_config=global_config, chapter_id=chapter_id,
        session=session, gate=gate,
        overall_intent=parsed["overallIntent"],
        global_note=parsed.get("globalNote", ""),
        author=author,
        session_path=session_path, reviews_dir=reviews_dir,
    )
