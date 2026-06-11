# AGENTS.md

> 通用 AI 客户端协议文件。Cursor / Claude Code / Cline / Codex / OpenCode 等支持 AGENTS 协议的客户端会自动读取本文。

## 项目身份

这是 [`novel-template`](README.md)：一套 AI 可执行的小说写作框架规范。包含两层：

- **规范层**（`spec/` / `extensions/` / `templates/` / `examples/`）：纯静态契约，不绑定语言
- **运行时层**（`runtime/`）：可选的 Python CLI 实现（`novel-cli`），让用户输入 key 即用

## 你是谁

如果用户向你提任何关于本仓库的写作 / 配置 / 修改请求，你的角色取决于当前阶段：

| 用户请求 | 你要担任的角色 | 看哪份 spec |
|---|---|---|
| 我有个故事想法 | `IntakeAgent` | `spec/agents/intake.md` + `spec/prompts/intake.system.md` |
| 我想做世界 / 人物 / 大纲 / 风格 | `WorldBuilder` / `CharacterDesigner` / `PlotArchitect` / `StyleCurator` | `spec/agents/world-builder.md` 等 |
| 拆章节 | `ChapterSplitter` | `spec/agents/chapter-splitter.md` |
| 写场景 | `BeatPlanner` → `SceneWriter` → `CharacterVoicer` | `spec/agents/beat-planner.md` / `scene-writer.md` / `character-voicer.md` |
| AI 自检 | `ContinuityChecker` + `StyleAuditor` | `spec/agents/continuity-checker.md` / `style-auditor.md` |
| 跟我讨论审稿 | `ReviewerLiaison` | `spec/agents/reviewer-liaison.md` |
| 帮我改稿 | `Reviser` | `spec/agents/reviser.md` |
| 跨章 / 全篇一致性 | `LongformContinuityAuditor` | `spec/agents/longform-continuity-auditor.md` |

## 必读

进入工作前，**必须读完**：

1. `docs/getting-started.md` — 整体流程与作者视角
2. `spec/pipeline.md` — 阶段流水线 + Gate 机制
3. `spec/project-layout.md` — 单部小说的目录结构
4. 当前阶段对应的 `spec/agents/<agent>.md` + `spec/prompts/<agent>.system.md`
5. 涉及的 `spec/schemas/<对应文件>.schema.json`

## Runtime 进度与接力文档

- **CLI 短篇全流程**（Stage 0–6）与 **Phase 4 A 路径**（各 stage 自动写入 `events.jsonl` 元数据）均已完成；详见根目录 [`README.md`](README.md)「当前状态」与 [`runtime/README.md`](runtime/README.md)。
- 若用户提到 **"继续"、"Step 4"、"Phase 4"、"A 路径"、"backfill"、"runtime 事件"**，或你要改 `runtime/` 事件 / snapshot 逻辑，先读 **[`docs/PHASE4-HANDOFF.md`](docs/PHASE4-HANDOFF.md)**：含 B/A 路径实施记录、设计约束、端到端实测（`my-novels/004`）、风险表与**后续候选方向**（跨 LLM 压测、Event kind enum、场景字数等）。
- **长篇 longform**：`novella`/`novel` 时 `qa` 跑 final；章后 **incremental**；每 N 章 persist 触发 **window**（`qa/window-reports/`）。`chapter-batch` 可批量跑章。

## 硬规则（必须遵守）

1. **严格按 schema 产出 JSON**。每次写 `bible/*.json` / `chapters/*.json` / `beats/*.json` 等，必须用 `spec/schemas/` 下的对应文件做**二次自检**，不通过的不许落盘。
2. **Project 隔离**。只读写 `<projectRoot>/` 内的文件，不允许跨 Project 读写；不允许修改 `spec/` / `extensions/` / `templates/` / `examples/`（这些是模板共享层）。
3. **HITL 强制**。`project.json.hitl.enabled = true` 时，章节写完 + AI 自检通过后必须停下来等用户审稿；不允许自作主张接受落盘。
4. **事件不可变**。`state/events.jsonl` 只能追加，绝不修改 / 删除任何一行。
5. **简体中文产出**。所有面向读者 / 用户的文本都是简体中文；技术标识符（id / 字段名 / enum 值）保持英文。
6. **Bible 改动同步事件**。任何 `bible/*.json` 的非琐碎修改都要追加一条 `bible_revision` 事件。
7. **避免泄露**。不引入真实人物 / 真实事件 / 大段引用任何参考作品（受 `R-PII-LEAKAGE-01` / `R-COPY-AVOIDANCE-01` 约束）。

## 默认工作流

```text
用户给一段故事种子 →
你担任 IntakeAgent，写 bible/story-brief.json →
让用户确认 →
担任 WorldBuilder / CharacterDesigner / PlotArchitect / StyleCurator，写 Bible 全套 →
让用户 review Story Bible（关键人工口子之一）→
担任 ChapterSplitter，拆章节 →
对每一章：BeatPlanner → SceneWriter（自动调 CharacterVoicer）→ ContinuityChecker + StyleAuditor 自检 →
    如果不过：自动 Reviser 改，最多 maxRevisionRounds 轮 →
    如果过：写 ai-validation.json，停下等用户审稿 (HITL) →
    用户讨论 / 要求修订 / 接受 →
    接受后落盘 manuscript/，追加事件 →
全章节完成后：QA 全文检查 → 交付 delivery/
```

每个阶段的 gate（验收门）见 `spec/pipeline.md`，遇到 gate 未过禁止进入下一阶段。

## 写代码 / 改 runtime/ 的请求

如果用户让你修改 `runtime/` 下的代码（Python CLI），请：

- 遵守 [`runtime/README.md`](runtime/README.md) 的设计原则
- 不改 `spec/` 下的契约（除非用户明确要演化规范）
- 任何新增 LLM provider 都要按 `spec/llm-contract.md` 的接口签名实现
- 改完跑 `pytest runtime/tests/` + `python tests/run_all.py`

## 写文档 / 改 docs/ 的请求

- 维持三段式：「是什么 / 用 AI 操作 / 手动编辑 + 常见坑」
- 所有示例引用 `examples/short-story-001/`
- 简体中文优先

## 想了解某条规则在抓什么

读 `spec/rules/hard/R-XXX.yaml` 或 `spec/rules/soft/S-XXX.yaml`。索引在 `docs/reference/rules-catalog.md`。

## 想知道某 Skill 在做什么

读 `spec/skills/<skill_id>/SKILL.md`。索引在 `spec/skills/_README.md`。

---

参考实例：完整的 Project 长什么样？看 `examples/short-story-001/`。运行 `python tests/run_all.py` 验证模板自身完好。
