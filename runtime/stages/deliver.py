# 该文件由 Cursor 自动生成
"""Stage 6 · delivery（交付）。

输出 4 个文件（spec/pipeline.md 第二节 Stage 6 + spec/project-layout.md）：
  delivery/
    ├─ story.md                 完整成稿（全部 PERSISTED 章节拼合）
    ├─ character-sheet.md       人物表（bible/characters + snapshot 最终状态）
    ├─ timeline.md              事件时间线（events.jsonl 过滤 + 按 storyTime 排序）
    └─ relationship-graph.md    关系演化（bible/relationships + events 中关系类事件 + mermaid 图）

全程序化无 LLM 调用（按 spec 明确："由编排器编译，不需 LLM"）。

前置硬要求：
  - 全部章节 status == PERSISTED
  - 存在 qa/final-qa.json 且 pass=true（pass=false 时报 warning，加 --skip-qa-check 才放行）

落事件：bible_revision，summary "Delivery 完成"。
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config import GlobalConfig, ProjectConfig
from ..errors import StageError
from ..events import append_event, materialize_current_snapshot
from . import _chapter_state as cs


def run(
    *,
    project: ProjectConfig,
    global_config: GlobalConfig,
    force: bool = False,
    skip_qa_check: bool = False,
) -> dict[str, Any]:
    chapters = cs.load_chapters(project.project_root)
    if not chapters:
        raise StageError("chapters/chapters.json 缺失或空。")

    # ── 1. 前置校验 ──
    not_persisted = [c["id"] for c in chapters if c.get("status") != "PERSISTED"]
    if not_persisted:
        raise StageError(
            f"以下章节尚未 PERSISTED，无法交付：{not_persisted}\n"
            "请先跑 novel-cli persist <project> <chapter>。"
        )

    qa_gate_path = project.project_root / "qa" / "final-qa.json"
    qa_gate: dict[str, Any] = {}
    if qa_gate_path.exists():
        try:
            qa_gate = json.loads(qa_gate_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            qa_gate = {}
    if not qa_gate and not skip_qa_check:
        raise StageError(
            "未找到 qa/final-qa.json。请先跑 novel-cli qa 或加 --skip-qa-check 强制交付。"
        )
    if qa_gate and not qa_gate.get("pass") and not skip_qa_check:
        raise StageError(
            f"qa 未通过（overall={qa_gate.get('score',{}).get('overall')}）。"
            "请先修复或加 --skip-qa-check 强制交付。"
        )

    delivery_dir = project.project_root / "delivery"
    delivery_dir.mkdir(parents=True, exist_ok=True)

    # ── 2. 加载数据源 ──
    bible = project.project_root / "bible"
    style = _read_json_if_exists(bible / "style.json", {})
    characters = _load_dir(bible / "characters")
    relationships = _load_dir(bible / "relationships")
    events = _read_events(project.project_root / "state" / "events.jsonl")
    # 与 qa.run() 对称：强制 re-materialize，避免渲染 character-sheet / relationship-graph
    # 时用到滞后的 current.json（character-sheet 的「故事终态」一列直接读它）。
    current_snap = materialize_current_snapshot(project.project_root)

    project_title = project.title or project.id
    written: dict[str, Path] = {}

    # ── 3. story.md ──
    if not force and any(delivery_dir.glob("*.md")):
        raise StageError(
            f"{delivery_dir.relative_to(project.project_root)} 已存在交付文件。"
            "用 --force 覆盖。"
        )
    story_path = delivery_dir / "story.md"
    story_path.write_text(
        _render_story_md(project, chapters, style),
        encoding="utf-8",
    )
    written["story.md"] = story_path

    # ── 4. character-sheet.md ──
    sheet_path = delivery_dir / "character-sheet.md"
    sheet_path.write_text(
        _render_character_sheet(project_title, characters, current_snap),
        encoding="utf-8",
    )
    written["character-sheet.md"] = sheet_path

    # ── 5. timeline.md ──
    timeline_path = delivery_dir / "timeline.md"
    timeline_path.write_text(
        _render_timeline(project_title, events, chapters),
        encoding="utf-8",
    )
    written["timeline.md"] = timeline_path

    # ── 6. relationship-graph.md ──
    graph_path = delivery_dir / "relationship-graph.md"
    graph_path.write_text(
        _render_relationship_graph(
            project_title, characters, relationships, events, current_snap,
        ),
        encoding="utf-8",
    )
    written["relationship-graph.md"] = graph_path

    # ── 7. 事件 ──
    total_words = _total_word_count(project, chapters)
    append_event(
        project.project_root,
        kind="bible_revision",
        project_id=project.id,
        summary=f"Delivery 完成：{len(chapters)} 章 / {total_words} 字 / 4 个交付文件",
        story_time="INIT",
        source_refs={
            "agentId": "deliver-stage",
            "stageId": "delivery",
        },
        tags=["delivery"],
    )

    return {
        "files": {k: v.relative_to(project.project_root) for k, v in written.items()},
        "chapter_count": len(chapters),
        "word_count": total_words,
        "qa_passed": bool(qa_gate.get("pass")) if qa_gate else None,
    }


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


def _total_word_count(project: ProjectConfig, chapters: list[dict[str, Any]]) -> int:
    total = 0
    for ch in chapters:
        meta_path = project.project_root / "manuscript" / f"{ch['id']}.meta.json"
        if meta_path.exists():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                total += int(meta.get("wordCount", 0))
            except (OSError, json.JSONDecodeError, ValueError):
                continue
    return total


# ──────────── 1) story.md ────────────


def _render_story_md(
    project: ProjectConfig,
    chapters: list[dict[str, Any]],
    style: dict[str, Any],
) -> str:
    """把所有 manuscript/<ch>.md 内容拼接成完整成稿。"""
    title = project.title or project.id
    chapters_sorted = sorted(chapters, key=lambda c: c.get("index", 9999))

    parts: list[str] = [
        f"# 《{title}》",
        "",
        f"> **类型**：{project.raw.get('genre', '')}  |  "
        f"**篇幅**：{project.raw.get('lengthCategory', '')}  |  "
        f"**语言**：{project.raw.get('language', 'zh-CN')}",
    ]
    syn = project.raw.get("synopsis")
    if syn:
        parts.append(f"> {syn}")
    parts.append("")
    parts.append(f"_交付时间：{_now()}_")
    parts.append("")
    parts.append("---")
    parts.append("")
    parts.append("## 章节目录")
    parts.append("")
    for ch in chapters_sorted:
        parts.append(f"- 第 {ch.get('index', '?')} 章 · {ch.get('title', ch.get('id'))}")
    parts.append("")
    parts.append("---")
    parts.append("")

    for ch in chapters_sorted:
        ms_md = project.project_root / "manuscript" / f"{ch['id']}.md"
        if not ms_md.exists():
            parts.append(f"## 第 {ch.get('index', '?')} 章 · {ch.get('title', ch.get('id'))}")
            parts.append("")
            parts.append("（manuscript 文件缺失）")
            parts.append("")
            continue
        text = ms_md.read_text(encoding="utf-8")
        # 去掉 frontmatter（--- 开头到下一个 --- 结束）
        if text.startswith("---"):
            end = text.find("\n---", 4)
            if end > 0:
                text = text[end + 4:].lstrip("\n")
        # 章内的一级标题（# 第 X 章...）保留，二级标题改不动
        parts.append(text.rstrip())
        parts.append("")
        parts.append("---")
        parts.append("")

    return "\n".join(parts) + "\n"


# ──────────── 2) character-sheet.md ────────────


def _render_character_sheet(
    title: str,
    characters: list[dict[str, Any]],
    current_snap: dict[str, Any],
) -> str:
    parts: list[str] = [
        f"# 《{title}》— 人物表",
        "",
        f"_生成时间：{_now()}_",
        "",
    ]
    snap_chars = current_snap.get("characters") or {}

    for ch in sorted(characters, key=lambda c: c.get("id", "")):
        cid = ch.get("id", "?")
        name = ch.get("name", "?")
        # spec character.schema：核心字段在 ch.core / ch.modules.xxx；同时兼容老的扁平 schema
        core = ch.get("core") or {}
        modules = ch.get("modules") or {}

        parts.append(f"## {name}（`{cid}`）")
        parts.append("")
        # 基本
        basics_rows: list[tuple[str, str]] = []
        age_stage = (core.get("age") or {}).get("stage") or ch.get("ageStage")
        if age_stage:
            basics_rows.append(("年龄段", str(age_stage)))
        role = core.get("roleInStory") or ch.get("role") or ch.get("kind")
        if role:
            basics_rows.append(("角色定位", str(role)))
        occupation = core.get("occupation")
        if occupation:
            basics_rows.append(("职业", str(occupation)))
        short_desc = core.get("shortDescription")
        if short_desc:
            basics_rows.append(("简介", str(short_desc)[:300]))
        # 背景：bible.modules.background 整体压一行 / 兼容老 ch.background
        bg = modules.get("background") or ch.get("background")
        if isinstance(bg, dict):
            bg_str = "；".join(f"{k}：{v}" for k, v in bg.items() if v)
            if bg_str:
                basics_rows.append(("背景", bg_str[:400]))
        elif isinstance(bg, str) and bg:
            basics_rows.append(("背景", bg[:400]))
        if basics_rows:
            parts.append("### 基本")
            parts.append("")
            for k, v in basics_rows:
                parts.append(f"- **{k}**：{v}")
            parts.append("")

        # 价值观
        values = core.get("values") or []
        if values:
            parts.append("### 价值观")
            parts.append("")
            parts.append(f"- {', '.join(str(v) for v in values)}")
            parts.append("")

        # 性格：bible.modules.personality.bigfive / 兼容老 ch.personality
        personality = modules.get("personality") or ch.get("personality") or {}
        bigfive = personality.get("bigfive") or {}
        if bigfive or personality.get("core") or personality.get("tags"):
            parts.append("### 性格")
            parts.append("")
            if personality.get("core"):
                parts.append(f"- **核心**：{personality['core']}")
            if personality.get("tags"):
                parts.append(
                    f"- **标签**：{', '.join(str(t) for t in personality['tags'])}"
                )
            if bigfive:
                parts.append("- **Big Five**：")
                for k_, v_ in bigfive.items():
                    parts.append(f"  - {k_}: {v_}")
            parts.append("")

        # 声音特征：bible.modules.speech / 兼容老 ch.voice
        voice = modules.get("speech") or ch.get("voice") or {}
        if voice:
            parts.append("### 声音特征")
            parts.append("")
            for k, label in (
                ("register", "语域"), ("verbosity", "话量"),
                ("volume", "音量"), ("pace", "语速"),
                ("vocabulary", "用词"), ("sample", "示例"),
            ):
                v = voice.get(k)
                if v:
                    parts.append(f"- **{label}**：{v}")
            parts.append("")

        # 目标：bible.core.goals / 兼容老 ch.goals
        goals = core.get("goals") or ch.get("goals") or []
        if goals:
            parts.append("### 目标")
            parts.append("")
            for g in goals:
                gid = g.get("id", "")
                desc = g.get("description", "")
                kind = g.get("type") or g.get("kind") or ""
                status = g.get("status", "")
                status_tag = f" ({status})" if status else ""
                parts.append(f"- `{gid}` [{kind}]{status_tag} {desc}")
            parts.append("")

        # snapshot 最终状态
        snap_state = snap_chars.get(cid)
        if snap_state:
            # bible 已展示过的字段跳过；保留 finalState/emotionalState 这类终局信息
            skip_keys = {"name", "ageStage", "id", "role", "background",
                         "personality", "voice", "goals"}
            rows = _format_snap_state_rows(snap_state, skip_keys=skip_keys)
            if rows:
                parts.append("### 故事终态（来自 state/current.json）")
                parts.append("")
                parts.extend(rows)
                parts.append("")

        parts.append("---")
        parts.append("")

    return "\n".join(parts) + "\n"


def _format_snap_state_rows(
    snap_state: dict[str, Any], *, skip_keys: set[str],
) -> list[str]:
    """把 snapshot.characters/<id> 的剩余字段格式化为 markdown 列表行。

    嵌套 dict 展开为缩进子列表；None / 空字典直接跳过。
    """
    out: list[str] = []
    for k, v in snap_state.items():
        if k in skip_keys:
            continue
        if v is None or v == {} or v == []:
            continue
        if isinstance(v, dict):
            sub_lines: list[str] = []
            for sub_k, sub_v in v.items():
                if sub_v is None:
                    continue
                sub_lines.append(f"  - **{sub_k}**：{sub_v}")
            if sub_lines:
                out.append(f"- **{k}**：")
                out.extend(sub_lines)
        elif isinstance(v, list):
            out.append(f"- **{k}**：{', '.join(str(x) for x in v if x is not None)}")
        else:
            out.append(f"- **{k}**：{v}")
    return out


# ──────────── 3) timeline.md ────────────


# 故事内事件（影响世界 / 人物 / 关系 / 知识的事件），不含元事件
_STORY_EVENT_KINDS = {
    "scene_confirmed", "chapter_confirmed",
    "goal_status_change", "relationship_label_change", "secret_revealed",
    "foreshadow_opened", "foreshadow_closed", "knowledge_acquired",
    "offscreen_event", "time_skip", "location_travel", "age_progression",
    "character_introduced", "character_exit",
    "subplot_started", "subplot_resolved",
    "world_state_change", "wealth_level_change", "social_status_change",
    "possession_acquired", "possession_lost",
    "character_attribute_change",
}


def _render_timeline(
    title: str,
    events: list[dict[str, Any]],
    chapters: list[dict[str, Any]],
) -> str:
    parts: list[str] = [
        f"# 《{title}》— 事件时间线",
        "",
        f"_生成时间：{_now()}_",
        "",
        "按 `storyTime` 升序排列；仅展示故事内事件（不含 bible_revision 等元事件）。",
        "",
    ]

    # 排序：先按 storyTime（可能是 ISO 8601 字符串或自然语言），再按 realIndex
    def sort_key(ev: dict[str, Any]) -> tuple[str, int]:
        st = ev.get("storyTime") or "ZZZZ"
        ri = int(ev.get("realIndex") or 0)
        return (st, ri)

    story_events = [e for e in events if e.get("kind") in _STORY_EVENT_KINDS]
    story_events.sort(key=sort_key)

    # 章节区间映射，便于补 chapterId
    ch_by_id = {c.get("id"): c for c in chapters}

    if not story_events:
        parts.append("_（无故事内事件。可能尚未在 SceneWriter 中落事件，或 events.jsonl 仅含 bible_revision。）_")
        parts.append("")
        return "\n".join(parts) + "\n"

    parts.append("| 故事时间 | 章节 | kind | 概述 | 涉及角色 |")
    parts.append("| --- | --- | --- | --- | --- |")
    for ev in story_events:
        st = ev.get("storyTime") or "?"
        kind = ev.get("kind", "?")
        summ = (ev.get("summary") or "")[:120].replace("|", "／").replace("\n", " ")
        refs = ev.get("sourceRefs") or {}
        cid = refs.get("chapterId") or _infer_chapter(st, ch_by_id) or "—"
        chars = _extract_characters_from_event(ev)
        chars_label = ", ".join(chars) if chars else "—"
        parts.append(f"| {st} | `{cid}` | `{kind}` | {summ} | {chars_label} |")
    parts.append("")
    parts.append(f"_共 {len(story_events)} 条故事内事件。_")
    return "\n".join(parts) + "\n"


def _extract_characters_from_event(ev: dict[str, Any]) -> list[str]:
    """从 sourceRefs 和 consequences[].path 里抽出涉及的 ch-XXX。"""
    found: set[str] = set()
    refs = ev.get("sourceRefs") or {}
    for k in ("characterId", "targetCharacterId", "fromCharacterId", "toCharacterId"):
        v = refs.get(k)
        if isinstance(v, str) and v.startswith("ch-"):
            found.add(v)
    for cons in ev.get("consequences") or []:
        path = cons.get("path", "")
        # path 形如 characters/ch-001/...
        for piece in path.split("/"):
            if piece.startswith("ch-"):
                found.add(piece)
    return sorted(found)


def _infer_chapter(story_time: str, ch_by_id: dict[str, dict[str, Any]]) -> str | None:
    """根据 storyTime 落在哪个章节的 [storyTimeStart, storyTimeEnd] 区间，推断 chapter id。

    全局退化策略；不需要太精确，主要给 timeline 报表更易读。
    """
    if not story_time or story_time in ("INIT", "?", "ZZZZ"):
        return None
    for cid, ch in ch_by_id.items():
        s = ch.get("storyTimeStart") or ""
        e = ch.get("storyTimeEnd") or s
        if s and s <= story_time <= e:
            return cid
    return None


# ──────────── 4) relationship-graph.md ────────────


def _render_relationship_graph(
    title: str,
    characters: list[dict[str, Any]],
    relationships: list[dict[str, Any]],
    events: list[dict[str, Any]],
    current_snap: dict[str, Any],
) -> str:
    parts: list[str] = [
        f"# 《{title}》— 关系演化图",
        "",
        f"_生成时间：{_now()}_",
        "",
    ]

    # 角色名映射
    name_by_id = {c.get("id"): c.get("name", c.get("id")) for c in characters}

    # ── mermaid 关系网络（最终态） ──
    parts.append("## 关系网络（最终态）")
    parts.append("")
    parts.append("```mermaid")
    parts.append("graph LR")
    # 节点
    for cid, name in sorted(name_by_id.items()):
        if cid:
            parts.append(f"  {_mid(cid)}[{name}（{cid}）]")
    # 关系边——从 bible/relationships + snapshot.relationships 合并取最新
    snap_rels = current_snap.get("relationships") or {}
    rendered: set[tuple[str, str]] = set()
    for rel in relationships:
        a = rel.get("aCharacterId") or rel.get("fromCharacterId") or rel.get("source")
        b = rel.get("bCharacterId") or rel.get("toCharacterId") or rel.get("target")
        if not a or not b:
            continue
        key = tuple(sorted((a, b)))
        if key in rendered:
            continue
        rendered.add(key)
        label = _relation_label(rel, snap_rels.get(rel.get("id")) or {})
        parts.append(f"  {_mid(a)} -- \"{label}\" --> {_mid(b)}")
    parts.append("```")
    parts.append("")

    # ── 关系演化时间线（基于 events.jsonl 里 relationship_label_change 事件） ──
    parts.append("## 关系演化历史")
    parts.append("")
    rel_events = [
        e for e in events
        if e.get("kind") in ("relationship_label_change", "secret_revealed")
    ]
    if not rel_events:
        parts.append("_无可视化的关系演化事件。可能未在 SceneWriter 中落关系事件。_")
    else:
        parts.append("| 故事时间 | 事件 | 概述 |")
        parts.append("| --- | --- | --- |")
        for ev in sorted(rel_events, key=lambda e: e.get("storyTime", "ZZZZ")):
            st = ev.get("storyTime", "?")
            kind = ev.get("kind", "?")
            summ = (ev.get("summary") or "")[:160].replace("|", "／").replace("\n", " ")
            parts.append(f"| {st} | `{kind}` | {summ} |")
    parts.append("")

    # ── bible/relationships 详细列表（每条一节） ──
    if relationships:
        parts.append("## 关系明细")
        parts.append("")
        for rel in relationships:
            a = rel.get("aCharacterId") or rel.get("fromCharacterId") or "?"
            b = rel.get("bCharacterId") or rel.get("toCharacterId") or "?"
            a_name = name_by_id.get(a, a)
            b_name = name_by_id.get(b, b)
            label = _relation_label(rel, snap_rels.get(rel.get("id")) or {})
            parts.append(f"### {a_name} ↔ {b_name}")
            parts.append("")
            parts.append(f"- **关系**：{label}")
            for k, v_label in (("stage", "阶段"), ("trust", "信任度"), ("affinity", "亲密度")):
                v = rel.get(k)
                if v is not None:
                    parts.append(f"- **{v_label}**：{v}")
            history = rel.get("history") or []
            if history:
                parts.append("- **历史节点**：")
                for h in history[:8]:
                    when = h.get("storyTime") or h.get("when") or ""
                    note = h.get("note") or h.get("summary") or ""
                    parts.append(f"  - `{when}` {note}")
            parts.append("")

    return "\n".join(parts) + "\n"


_MID_RE = re.compile(r"[^a-zA-Z0-9]")


def _mid(node_id: str) -> str:
    """把 ch-001 转成 ch_001，mermaid node id 安全。"""
    return _MID_RE.sub("_", node_id) or "n"


def _relation_label(rel: dict[str, Any], snap_state: dict[str, Any]) -> str:
    """优先用 snapshot 里的最新 label，没有则用 bible 的 stage。"""
    label = snap_state.get("label") or rel.get("label") or rel.get("stage") or "unknown"
    return str(label)
