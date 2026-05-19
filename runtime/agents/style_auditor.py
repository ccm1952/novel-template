# 该文件由 Cursor 自动生成
"""StyleAuditorAgent。

按 StyleProfile + rubric 对 SceneDraft 做 7 维度评分，并产出风格 issues[]。
"""
from __future__ import annotations

import json
import re
import uuid
from typing import Any

from ..errors import LLMSchemaError
from ..validators import validate_against
from ._base import BaseAgent

# 把 LLM 偶尔写错的 ref 归一化为合法形式。
# 处理：
#   1) scene-ch-ep01-02            → scene-ep01-02
#   2) para-3 / line-12 / 中文描述 → <currentSceneId>:para-3 / <currentSceneId>:line-12
#   3) 自然语言（"午休教室场景"） → <currentSceneId>
#   4) 已合法形式                  → 原样保留
_SCENE_FULL = re.compile(r"^scene-[a-zA-Z0-9_-]+(:(para|line)-\d+)?$")
_BARE_PARA_LINE = re.compile(r"^(para|line)-\d+$")
_SCENE_CH_PREFIX = re.compile(r"^scene-ch-(ep[0-9]{2,4})(.*)$")


def _normalize_ref(raw_ref: str, current_scene_id: str) -> str:
    if not raw_ref or not isinstance(raw_ref, str):
        return current_scene_id

    ref = raw_ref.strip()

    # 模式 1：scene-ch-epXX-YY → scene-epXX-YY
    m = _SCENE_CH_PREFIX.match(ref)
    if m:
        ref = f"scene-{m.group(1)}{m.group(2)}"

    # 模式 2：形式合法 → 还要确保 scene id 部分指向当前场景
    # 关键：LLM 偶尔会写 scene-unknown:line-5 这种「格式合法但 ID 是占位」的 ref。
    # 强制把 scene id 部分替换为当前正在审计的 scene id，保留 :para-N / :line-N 后缀。
    if _SCENE_FULL.match(ref):
        base = ref.split(":", 1)[0]
        suffix = ref[len(base):]  # 含前导冒号，或为空串
        if base != current_scene_id:
            return f"{current_scene_id}{suffix}"
        return ref

    # 模式 3：裸 para-N / line-N → 加 scene 前缀
    if _BARE_PARA_LINE.match(ref):
        return f"{current_scene_id}:{ref}"

    # 模式 4：自然语言 / 无法识别 → 回退到 scene id
    return current_scene_id


STYLE_DIMENSIONS = [
    "叙述声音", "句子节奏", "对白自然度", "修辞契合",
    "词汇层级", "视角稳定", "整体节奏",
]


class StyleAuditorAgent(BaseAgent):
    agent_id = "style-auditor"
    stage_id = "ai-validation"
    tier = "small"
    purpose = "style-auditor"
    schema_name = None
    prompt_template_path = "prompts/style-auditor.system.md"
    response_kind = "json_object"
    max_output_tokens = 4096

    def template_vars(self) -> dict[str, Any]:
        base = super().template_vars()
        ex = self.ctx.extra
        base["mode"] = ex.get("mode", "scene")
        base["text"] = ex.get("text", "")
        base["styleProfile"] = json.dumps(ex.get("styleProfile", {}), ensure_ascii=False, indent=2)
        base["rubricSummary"] = ex.get(
            "rubricSummary",
            "（MVP 占位）7 维度等权：叙述声音 / 句子节奏 / 对白自然度 / 修辞契合 / "
            "词汇层级 / 视角稳定 / 整体节奏。",
        )
        return base

    def build_system_message(self) -> str:
        text = ""
        if self.prompt_template_path:
            path = self.ctx.global_config.spec_dir / self.prompt_template_path
            text = self.render_template(path.read_text(encoding="utf-8"))

        issue_schema = self._read_schema("Issue")
        directive = (
            "\n\n# 严格 JSON 输出契约\n\n"
            "输出对象：\n"
            "```json\n"
            "{\n"
            '  "overall": 0.83,\n'
            '  "dimensions": { "叙述声音": 0.85, "句子节奏": 0.80, "对白自然度": 0.78,\n'
            '                 "修辞契合": 0.82, "词汇层级": 0.88, "视角稳定": 0.90, "整体节奏": 0.78 },\n'
            '  "issues": [ /* Issue[] */ ],\n'
            '  "positiveNotes": ["…", "…"]\n'
            "}\n"
            "```\n"
            f"- `dimensions` 必须含全部 7 维度：{STYLE_DIMENSIONS}；\n"
            "- 每个分值 0-1 之间；\n"
            "- `overall` 取 7 项加权平均，简化为算术平均即可；\n"
            "- 维度分 < 0.6 → 至少一条 should 级 Issue；< 0.4 → 至少一条 must 级 Issue；\n"
            "- 每条 Issue 严格符合 Issue.schema.json（顶层无 projectId）；\n"
            "- `ruleId` 用 `S-STYLE-01` / `S-DIALOGUE-01` / `S-POV-01` / `S-PACE-01` 等软规则 ID；\n"
            "- text 字数 < 100 → 返回 `overall: null` + 一条 info 提示，不要打分。\n\n"
            "## ⚠️ Issue.location.ref 命名硬性要求\n\n"
            "- 必须用**完整的 scene id**（如 `scene-ep01-02`），**禁止**裸写 `para-3` / `chapter` / 自然语言描述（如「午休教室场景」）；\n"
            "- 指向段落：`<sceneId>:para-<N>` 形式，例如 `scene-ep01-02:para-7`；\n"
            "- 指向句子：`<sceneId>:line-<N>` 形式；\n"
            "- 指向整场：`<sceneId>`；\n"
            "- 当前场景的 scene id 见输入 SceneDraft.id 字段，**逐字复制**，不要篡改前缀（特别注意：是 `scene-ep01-XX`，不是 `scene-ch-ep01-XX`）。\n\n"
            "## Issue.schema.json（用于 issues 数组内每一项）\n\n"
            "```json\n" + json.dumps(issue_schema, ensure_ascii=False, indent=2) + "\n```\n\n"
            "# 输出方式\n\n"
            "**只输出一个 JSON 对象**。不要任何前后文字 / 注释 / 围栏。"
        )
        return (text + directive).strip()

    def _read_schema(self, name: str) -> dict[str, Any]:
        p = self.ctx.global_config.schemas_dir / f"{name}.schema.json"
        return json.loads(p.read_text(encoding="utf-8"))

    def build_user_message(self) -> str:
        return "请按上述契约输出风格评分 + issues。"

    def post_process(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 当前场景 ID（用于 location.ref 兜底归一化）
        current_scene_id = ((self.ctx.extra or {}).get("sceneDraft") or {}).get("id", "")
        # llm_based.score_text_style 是把 scene_draft 通过 extra 里某个 key 传进来的；兼容多种 key：
        if not current_scene_id:
            current_scene_id = ((self.ctx.extra or {}).get("scene") or {}).get("id", "")

        issues = payload.get("issues") or []
        for iss in issues:
            iss.pop("projectId", None)
            self.apply_envelope(iss, "Issue")
            iss.setdefault("createdBy", self.agent_id)
            # **强制覆写** id：LLM 自填的占位 id（iss-style-001 这种）会跨场景碰撞，
            # 让 RevisionBrief.linkedIssueIds 与 ReviewSession.issuesAtRound 出现重复引用。
            iss["id"] = f"iss-{uuid.uuid4().hex[:12]}"

            # 归一化 location.ref（StyleAuditor 经常写错前缀 / 漏 scene id）
            loc = iss.get("location") or {}
            if current_scene_id:
                normalized = _normalize_ref(loc.get("ref", ""), current_scene_id)
                loc["ref"] = normalized
                # location.type 也要合理：默认 scene；带 :para-N / :line-N 时升级类型
                if ":para-" in normalized:
                    loc["type"] = "paragraph"
                elif ":line-" in normalized:
                    loc["type"] = "line"
                else:
                    loc.setdefault("type", "scene")
                iss["location"] = loc

        payload["issues"] = issues
        payload.setdefault("dimensions", {})
        payload.setdefault("positiveNotes", [])
        return payload

    def validate_payload(self, payload: dict[str, Any]) -> None:
        sd = self.ctx.global_config.schemas_dir
        issues = payload.get("issues") or []
        if not isinstance(issues, list):
            raise LLMSchemaError("issues 必须是数组。", validation_errors=["issues: not array"])

        all_errors: list[str] = []
        dims = payload.get("dimensions") or {}
        if payload.get("overall") is not None:
            missing = [d for d in STYLE_DIMENSIONS if d not in dims]
            if missing:
                all_errors.append(f"dimensions 缺维度：{missing}")
            overall = payload.get("overall")
            if not isinstance(overall, (int, float)) or not (0 <= overall <= 1):
                all_errors.append(f"overall 必须 0-1 之间，当前 {overall}")
        for i, iss in enumerate(issues):
            errs = validate_against(iss, "Issue", sd)
            for e in errs:
                all_errors.append(f"issues[{i}]({iss.get('id','?')}).{e}")
        if all_errors:
            raise LLMSchemaError(
                f"StyleAuditor 输出不符合契约：{len(all_errors)} 处。",
                validation_errors=all_errors,
            )
