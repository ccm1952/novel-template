# 该文件由 Cursor 自动生成
"""写作指令与禁忌写后校验（check_writing_directives）。"""
from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Any

from ..rules_prompt import build_rules_prompt_bundle
from ..writing_directives import collect_writing_directives


def _issue(
    scene_id: str,
    severity: str,
    message: str,
    *,
    rule_id: str = "R-TABU-01",
) -> dict[str, Any]:
    return {
        "id": f"iss-{uuid.uuid4().hex[:12]}",
        "severity": severity,
        "category": "style",
        "ruleId": rule_id,
        "message": message,
        "createdBy": "skill:check_writing_directives",
        "location": {"type": "scene", "ref": scene_id},
    }


_DIALOG_RE = re.compile(r"[“「『\"]")


def check_writing_directives(
    scene_draft: dict[str, Any],
    *,
    project_root: Path,
    project_raw: dict[str, Any],
    chapter: dict[str, Any] | None = None,
    style_profile: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """校验正文是否违反 must 级禁忌 / 指令。"""
    scene_id = scene_draft.get("id", "scene-unknown")
    body = scene_draft.get("body") or ""
    if not body.strip():
        return []

    issues: list[dict[str, Any]] = []

    # brief / world 禁忌（简单子串匹配）
    bundle = build_rules_prompt_bundle(
        project_root=project_root, project_raw=project_raw, chapter=chapter,
    )
    for line in bundle.splitlines():
        if "[must/" not in line:
            continue
        # 提取「必须避免：XXX」或「禁忌] XXX」后的文本
        for prefix in ("必须避免：", "禁忌] ", "尺度] "):
            if prefix in line:
                phrase = line.split(prefix, 1)[-1].strip()
                if len(phrase) >= 2 and phrase in body:
                    issues.append(_issue(
                        scene_id, "must",
                        f"正文出现禁忌 / 必须避免项：「{phrase[:64]}」",
                        rule_id="R-TABU-01",
                    ))

    # 结构化 writingDirectives
    for d in collect_writing_directives(
        project_root=project_root, chapter=chapter, scope="chapter",
    ):
        if d.get("severity") != "must":
            continue
        text = (d.get("text") or "").strip()
        if not text:
            continue
        did = d.get("id", "")
        # 无直接引语 / 禁止对白
        if any(k in text for k in ("禁止直接引", "无直接引", "禁止引语", "不要对白")):
            if _DIALOG_RE.search(body):
                issues.append(_issue(
                    scene_id, "must",
                    f"写作指令 {did} 要求无/少直接引语，但正文含引号对白。",
                    rule_id="S-DIALOGUE-01",
                ))
        # 必须包含某关键词
        m = re.search(r"必须(?:出现|包含|写到)[「\"']?([^「\"'，。；]+)", text)
        if m:
            kw = m.group(1).strip()
            if kw and kw not in body:
                issues.append(_issue(
                    scene_id, "must",
                    f"写作指令 {did} 要求正文须包含「{kw}」，未找到。",
                    rule_id="wd-directive",
                ))
        # 禁止某关键词
        m2 = re.search(r"禁止[^「\"']*[「\"']?([^「\"'，。；]+)", text)
        if m2:
            kw = m2.group(1).strip()
            if kw and kw in body:
                issues.append(_issue(
                    scene_id, "must",
                    f"写作指令 {did} 禁止出现「{kw}」。",
                    rule_id="wd-directive",
                ))

    return issues
