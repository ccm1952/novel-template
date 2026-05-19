# 该文件由 Cursor 自动生成
"""review-form.md 的生成与解析。

editor / stop-resume 两个 HITL 模式共用本模块：
- 生成：从 ai-validation 报告 + scene drafts → 一份人类友好的 markdown 决策表；
- 解析：从用户编辑后的 markdown → (overallIntent, globalNote)。

设计原则（MVP）：
- 决策极简：overallIntent 三选一（accept / request_revision / abort）；
- 不让人逐条勾选 issue。当用户选 request_revision 时，所有 must/should issue 自动
  转成 RevisionBrief.items 交给 Reviser；nice 级不动。
- 提供"全章备注"自由文本字段，捕获用户的方向性反馈。
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

OVERALL_INTENT_VALUES = ("accept", "request_revision", "abort")


# ─── 生成 ─────────────────────────────────────────────────────


def render_review_form(
    *,
    project_id: str,
    chapter_id: str,
    gate: dict[str, Any],
    scene_drafts: list[dict[str, Any]],
) -> str:
    """生成 review-form.md 内容。"""
    counts = (
        f"critical={gate.get('criticalCount', 0)}, "
        f"must={gate.get('mustCount', 0)}, "
        f"should={gate.get('shouldCount', 0)}, "
        f"nice={gate.get('niceCount', 0)}"
    )
    score = (gate.get("score") or {}).get("overall")
    score_s = f"{score:.2f}" if isinstance(score, (int, float)) else "n/a"
    pass_zh = "✓ 通过" if gate.get("pass") else "✗ 未通过"

    issues_by_sev = _group_by_severity(gate.get("issues") or [])

    lines: list[str] = [
        f"# 章节审稿表 — {chapter_id}",
        "",
        f"- 项目：`{project_id}`",
        f"- 自检状态：**{pass_zh}**",
        f"- Issue 计数：{counts}",
        f"- 风格综合分：{score_s}",
        "",
        "---",
        "",
        "## ① 总体决策（必填）",
        "",
        "**请在下面三行中保留一行（删掉另两行的开头 `#`，或直接删除其他两行）。**",
        "",
        "```",
        "overallIntent: accept              # 接受当前草稿，章节进入 CONFIRMED",
        "# overallIntent: request_revision  # 要求修订，必填下方备注 / 系统自动把 must+should issue 喂给 Reviser",
        "# overallIntent: abort             # 放弃本章（章节进入 ABORTED）",
        "```",
        "",
        "## ② 全章备注（可选 / request_revision 时强烈建议填）",
        "",
        "请在下面 ``` 围栏内写你对本章的总体感受、修订方向、保留点。",
        "",
        "```",
        "（在此填写你的总体备注 / 修订方向 / 保留点。可以为空。）",
        "```",
        "",
        "---",
        "",
        "## ③ 自检问题速览（不需要修改这一节，仅供参考）",
        "",
    ]

    if not issues_by_sev["critical"] and not issues_by_sev["must"]:
        lines.append("> AI 自检无 critical / must 级问题。should / nice 级问题已交由 Reviser 在 minor_fix 阶段酌情处理。")
        lines.append("")

    for sev in ("critical", "must", "should", "nice"):
        issues = issues_by_sev[sev]
        if not issues:
            continue
        lines.append(f"### {sev}（{len(issues)} 条）")
        lines.append("")
        for it in issues:
            loc = it.get("location") or {}
            ref = loc.get("ref", "?")
            rule = it.get("ruleId", "?")
            cat = it.get("category", "?")
            msg = (it.get("message") or "").replace("\n", " ").strip()
            sugg = (it.get("suggestion") or "").replace("\n", " ").strip()
            lines.append(f"- **[{cat}]** `{rule}` @ `{ref}`")
            lines.append(f"  - {msg}")
            if sugg:
                lines.append(f"  - 建议：{sugg}")
        lines.append("")

    # 场景预览
    lines.append("---")
    lines.append("")
    lines.append("## ④ 章节场景速览（仅供参考）")
    lines.append("")
    lines.append("| 场景 | 字数 | beatId | POV |")
    lines.append("| --- | ---: | --- | --- |")
    for d in scene_drafts:
        lines.append(
            f"| `{d.get('id','?')}` | {d.get('wordCount',0)} | "
            f"`{d.get('beatId','?')}` | `{d.get('pov','?')}` |"
        )
    lines.append("")

    return "\n".join(lines) + "\n"


def _group_by_severity(issues: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    groups: dict[str, list[dict[str, Any]]] = {
        "critical": [], "must": [], "should": [], "nice": [], "info": [],
    }
    for it in issues:
        sev = it.get("severity", "info")
        if sev in groups:
            groups[sev].append(it)
    return groups


# ─── 解析 ─────────────────────────────────────────────────────


_INTENT_LINE = re.compile(
    r"^\s*overallIntent\s*:\s*(accept|request_revision|abort)\b",
    re.IGNORECASE,
)


def parse_review_form(text: str) -> dict[str, Any]:
    """解析人类编辑后的 review-form.md。

    返回 { "overallIntent": str, "globalNote": str }。

    解析规则：
    - overallIntent：扫描所有非 `#` 注释行，找到第一个 `overallIntent: <value>` 即为选择；
      若同时保留多行（用户没删干净），优先取第一个；若一个都没找到，抛 ValueError。
    - globalNote：第二个 ``` 围栏内的文本；若为空模板（含"在此填写"占位），返回空串。
    """
    if not text or not text.strip():
        raise ValueError("review-form.md 为空")

    intent = _extract_intent(text)
    if intent is None:
        raise ValueError(
            "未找到 overallIntent 选择。请在 ① 决策段落中保留一行未注释的 `overallIntent: ...`"
        )

    note = _extract_global_note(text)
    return {"overallIntent": intent, "globalNote": note}


def _extract_intent(text: str) -> str | None:
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        # 跳过注释行（开头是 #、//、; 等）
        if line.startswith("#") or line.startswith("//"):
            continue
        m = _INTENT_LINE.match(line)
        if m:
            return m.group(1).lower()
    return None


def _extract_global_note(text: str) -> str:
    """提取第二个 ``` 围栏的内容。

    第一个围栏是 overallIntent，第二个是 globalNote。
    """
    fences: list[str] = []
    in_fence = False
    buf: list[str] = []
    for raw in text.splitlines():
        stripped = raw.strip()
        if stripped.startswith("```"):
            if in_fence:
                fences.append("\n".join(buf).strip())
                buf = []
                in_fence = False
            else:
                in_fence = True
            continue
        if in_fence:
            buf.append(raw)
    if len(fences) < 2:
        return ""
    note = fences[1].strip()
    # 去掉占位
    if "在此填写" in note or not note:
        return ""
    return note


# ─── 落盘 ─────────────────────────────────────────────────────


def write_review_form(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def read_review_form(path: Path) -> str:
    return path.read_text(encoding="utf-8")
