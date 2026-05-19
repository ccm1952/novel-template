# 该文件由 Cursor 自动生成
"""ReviewSession / RevisionBrief 的纯 Python 协调逻辑（MVP，不调 LLM）。

替代 spec/agents/reviewer-liaison.md 中描述的 LLM Agent 的协调能力：
- 创建 / 加载 ReviewSession；
- 追加 message；
- 维护 state 状态机；
- 把 (overallIntent, globalNote, issues) 转成 RevisionBrief。

后续若要让 LLM 参与（如对话式 discuss / 自由文本解析），再实装真正的
ReviewerLiaisonAgent，本模块仍可作为状态管理基础设施复用。
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_HUMAN_ACTION = ("accept", "request_revision", "discuss", "abort")
_VALID_STATES = (
    "AI_VALIDATED", "AWAITING_HUMAN", "HUMAN_DISCUSSING",
    "HUMAN_REQUESTED_REVISION", "REVISING", "ESCALATED_TO_HUMAN",
    "CONFIRMED", "PERSISTED",
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _msg_id() -> str:
    return f"msg-{uuid.uuid4().hex[:12]}"


def _rs_id(chapter_id: str) -> str:
    short = chapter_id.replace("ch-", "")
    return f"rs-{short}-{uuid.uuid4().hex[:8]}"


def _rb_id(chapter_id: str) -> str:
    short = chapter_id.replace("ch-", "")
    return f"rb-{short}-{uuid.uuid4().hex[:8]}"


def _rbi_id(idx: int) -> str:
    return f"rbi-{idx:03d}-{uuid.uuid4().hex[:6]}"


def new_session(
    *,
    project_id: str,
    chapter_id: str,
    max_discussion_rounds: int = 5,
    max_revision_rounds: int = 3,
    initial_message: str | None = None,
    initial_issue_ids: list[str] | None = None,
    initial_gate_id: str | None = None,
    initial_draft_ids: list[str] | None = None,
) -> dict[str, Any]:
    """创建一个全新的 ReviewSession，state=AWAITING_HUMAN。"""
    now = _now_iso()
    # ReviewSession schema：issuesAtRound[i] 要求 minItems:1；draftVersions[i] 也要求 minItems:1。
    # 没有 issues / drafts 时，整条数组留空即可（外层是 array，maxItems:32 不约束 minItems）。
    session: dict[str, Any] = {
        "id": _rs_id(chapter_id),
        "projectId": project_id,
        "chapterId": chapter_id,
        "state": "AWAITING_HUMAN",
        "messages": [],
        "discussionRoundCount": 0,
        "maxDiscussionRounds": max_discussion_rounds,
        "revisionRoundCount": 0,
        "maxRevisionRounds": max_revision_rounds,
        "issuesAtRound": [list(initial_issue_ids)] if initial_issue_ids else [],
        "gateDecisionsAtRound": [initial_gate_id] if initial_gate_id else [],
        "draftVersions": [list(initial_draft_ids)] if initial_draft_ids else [],
        "revisionBriefs": [],
        "createdAt": now,
        "updatedAt": now,
    }
    if initial_message:
        append_message(session, role="system", content=initial_message)
    return session


def load_session(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def save_session(path: Path, session: dict[str, Any]) -> None:
    session["updatedAt"] = _now_iso()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(session, ensure_ascii=False, indent=2), encoding="utf-8")


def append_message(
    session: dict[str, Any],
    *,
    role: str,
    content: str,
    author: str | None = None,
    action: str | None = None,
    refs: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    msg = {
        "id": _msg_id(),
        "role": role,
        "ts": _now_iso(),
        "content": content[:8192] if isinstance(content, str) else str(content)[:8192],
    }
    if author:
        msg["author"] = author
    if action:
        msg["action"] = action
    if refs:
        msg["refs"] = refs
    session["messages"].append(msg)
    session["updatedAt"] = _now_iso()
    return msg


def apply_human_action(
    session: dict[str, Any],
    *,
    kind: str,
    author: str = "human",
    free_text: str = "",
    raise_on_invalid: bool = True,
) -> None:
    """处理一个 HumanAction，更新 session.state。

    kind ∈ accept / request_revision / discuss / abort。
    discussionRoundCount / state 都由本函数维护。
    """
    if kind not in _HUMAN_ACTION:
        if raise_on_invalid:
            raise ValueError(f"无效的 HumanAction.kind: {kind}")
        return

    if kind == "discuss":
        session["discussionRoundCount"] = int(session.get("discussionRoundCount", 0)) + 1
        if session["discussionRoundCount"] >= session.get("maxDiscussionRounds", 5):
            append_message(
                session, role="system",
                content="已达最大讨论轮次，请选择 accept / request_revision / abort 收尾。",
            )
        session["state"] = "HUMAN_DISCUSSING"
        append_message(
            session, role="human", content=free_text or "（讨论）",
            author=author, action="discuss",
        )
        return

    if kind == "accept":
        session["state"] = "CONFIRMED"
        session["finalConfirmedBy"] = author
        session["finalConfirmedAt"] = _now_iso()
        append_message(
            session, role="human", content=free_text or "接受当前草稿。",
            author=author, action="accept",
        )
        return

    if kind == "request_revision":
        session["state"] = "HUMAN_REQUESTED_REVISION"
        append_message(
            session, role="human",
            content=free_text or "要求修订。",
            author=author, action="request_revision",
        )
        return

    if kind == "abort":
        session["state"] = "ESCALATED_TO_HUMAN"  # MVP：abort 暂归为升级到人，spec 后续可加 ABORTED
        session["abortedReason"] = free_text or "human aborted"
        append_message(
            session, role="human", content=free_text or "放弃本章。",
            author=author, action="abort",
        )


# ─── RevisionBrief 转换 ──────────────────────────────────────


def issues_to_revision_brief(
    *,
    project_id: str,
    chapter_id: str,
    issues: list[dict[str, Any]],
    raw_text: str = "",
    global_note: str = "",
    author: str = "human",
    overall_intent: str = "minor_fix",  # accept / minor_fix / rewrite / discuss / abort
    applies_to_draft_version: int = 1,
    severity_filter: tuple[str, ...] = ("critical", "must", "should"),
) -> dict[str, Any]:
    """从 AI 自检 issues 生成 RevisionBrief。

    - 默认只把 critical/must/should 转成 items；nice 级丢弃。
    - critical → must（spec 中 RevisionBriefItem.severity 只允许 must/should/nice）。
    """
    items: list[dict[str, Any]] = []
    linked: list[str] = []
    for idx, iss in enumerate(issues, 1):
        sev = iss.get("severity", "info")
        if sev not in severity_filter:
            continue
        # critical → must（spec 限制）
        mapped_sev = "must" if sev == "critical" else sev if sev in ("must", "should", "nice") else "should"
        loc = iss.get("location") or {}
        ref = loc.get("ref") or "?"
        loc_type = _map_target_type(loc.get("type") or "scene")

        items.append({
            "id": _rbi_id(idx),
            "target": {"type": loc_type, "ref": ref},
            "issue": iss.get("message", "")[:1024],
            "suggestion": (iss.get("suggestion") or "")[:2048] or None,
            "severity": mapped_sev,
        })
        if iss.get("id"):
            linked.append(iss["id"])

    # 清掉 None 字段
    for it in items:
        if it.get("suggestion") is None:
            del it["suggestion"]

    brief: dict[str, Any] = {
        "id": _rb_id(chapter_id),
        "projectId": project_id,
        "chapterId": chapter_id,
        "appliesToDraftVersion": applies_to_draft_version,
        "fromHuman": True,
        "author": author,
        "createdAt": _now_iso(),
        "overallIntent": overall_intent,
        "items": items,
    }
    if raw_text:
        brief["rawText"] = raw_text[:8192]
    if global_note:
        brief["globalNote"] = global_note[:2048]
    if linked:
        brief["linkedIssueIds"] = linked[:32]
    return brief


def _map_target_type(loc_type: str) -> str:
    """Issue.location.type → RevisionBriefItem.target.type 的映射。"""
    mapping = {
        "scene": "scene",
        "paragraph": "paragraph",
        "line": "line",
        "character": "character",
        "relationship": "character",
        "goal": "character",
        "chapter": "chapter_level",
        "beat": "scene",
        "fact": "fact",
        "schema_path": "structure",
        "global": "chapter_level",
    }
    return mapping.get(loc_type, "scene")
