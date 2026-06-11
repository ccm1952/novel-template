# 变更日志

本项目的所有显著变更均会记录于此。

格式遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 约定，版本编号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

变更类型说明：

- **新增**：新增功能、新增文件、新增字段。
- **修改**：对既有功能的非破坏性改动。
- **废弃**：标记为即将移除，但当前版本仍可用。
- **修复**：错误修正。
- **移除**：已删除的功能或字段。
- **破坏**：不向后兼容的变更（仅出现在 MAJOR 版本升级中）。

---

## [未发布]

### 新增

- **Runtime · 戏剧结论簇（dramatic_resolution）**
  - 提出退婚 vs 主角回应分拆；`check_beat_scope_bleed` / `R-INTRA-CHAPTER-RESOLUTION-01` 拦截同章重复撕约、三年之约。

- **Runtime · 章内场景链（scene chain）**
  - drafting 注入前序场景摘要 / 末尾正文 / Beat opening·closingHook / 已完成主事件；
  - `check_intra_chapter_continuity` 写后校验（重复测验、时间倒流）；
  - `--force` 可在 `ESCALATED_TO_HUMAN` 等状态下重跑草稿。

- **Runtime 迭代 3：规则双通道 + window 扫描 + chapter-batch**
  - **E 规则双通道**：`runtime/rules_prompt.py` 写前注入 brief/world tabu/`writingDirectives`；`check_writing_directives` 写后校验；`project.runtime.injectRulesPrompt` / `validateWritingDirectives`。
  - **F2 window 扫描**：`run_longform_window_audit(mode=window)`；`novel-cli window-audit`；`persist` 每 N 章（`longformAuditTriggerEveryN`）自动触发，报告 `qa/window-reports/<ch>.json`。
  - **F3 chapter-batch**：`novel-cli chapter-batch` 批量 `beats` → `review-beats` → `chapter` → `persist`。
  - Schema：`Project.runtime` 新增 `longformWindowSize`、`longformAuditTriggerEveryN` 等。
  - 测试：`runtime/tests/test_iter3.py`（5 用例）；全量 150 passed。

- **Runtime · longform-continuity-auditor（Slice 1 · qa final + Slice 2 · incremental）**
  - `runtime/skills/longform.py` + `longform_extra.py`：offscreen / chronology / subplot / arc / travel / decay / drip / length_balance / death。
  - `lengthCategory ∈ {novella, novel}` 时 `novel-cli qa` 自动跑 **final** 全套 skill；`novel-cli qa --longform-llm` 可选 LLM 补漏。
  - **incremental**：`novel-cli chapter` / `validate-chapter` 在 AI 自检后追加长篇审计，issues 并入 `ai-validation.json`，并写 `drafts/<ch>/longform-incremental.json`。
  - `events.replay_event_list` + 按章过滤快照（深拷贝防 replay 污染）。
  - 测试：`runtime/tests/test_longform_skills.py`（12+ 用例）。

### 新增

- **Runtime Phase 4（A 路径）：各 stage 自动产元数据事件** —— 从零起的新项目无需 `backfill-events` 即可让 `qa` 拿到完整 `WorldSnapshot`（004 端到端实测：backfill 缺口 0、`qa` 直接 pass）。
  - **`preparation`**：`character_introduced`，consequences 完整 merge `core` + `modules`。
  - **`drafting`**：`scene_confirmed` 替代 `bible_revision`；可选 `SceneDraft.exitState` 物化情绪与关系（`relation_update`）。
  - **`review accept`**：`chapter_confirmed` 带 `completedChapterIds` / `completedOutlineNodeIds` consequences；结局章另发 `character_attribute_change` 弧线终态。
  - **`backfill-events`**：角色物化与 preparation 对齐（`core` + `modules` 嵌套结构）。
  - **spec**：`SceneDraft.schema.json` 新增可选 `exitState`；`scene-writer` prompt 注入 `relevantRelationships`。
  - **测试**：`test_preparation_emits_character_introduced`、`test_drafting_emits_scene_confirmed`、`test_review_emits_arc_events`、`test_qa_rematerializes_snapshot` 等；`pytest runtime/tests/` 共 121 passed。

### 修复

- **`qa` / `deliver` 入口自动 `materialize_current_snapshot`** —— 修复上游 stage append 事件后 `state/current.json` 滞后导致 qa 误判。
- **`drafting`**：兼容 `bible/relationships.json` 裸 list 与 `{"items": []}` 两种历史格式。

### 新增

- **`novel-cli backfill-events <project>` 新命令** —— 一次性补齐跨章 metadata 事件（**老项目兜底**；A 路径之后的新项目通常不需要）。
  - **背景**：早期 runtime 的 `persist` / `drafting` / `preparation` 没在 `events.jsonl` 写入足够的"角色物化 / 大纲节点完成 / 章节完成 / 弧线推进"事件，导致 `state/current.json` 中 `characters` / `completedChapterIds` / `completedOutlineNodeIds` 长期为空，进而让 `qa` 的跨章 skill 拿不到数据、误报 critical。
  - **本命令**会扫描 `bible/characters` + `chapters.json` + `outline.json` 与现有 `events.jsonl` 对照，**只在末尾追加**缺失的事件（按 spec 不可变约束）：
    - `character_introduced` × N — 把 bible 角色物化到 `snapshot.characters`
    - `project_milestone` × N — 推进 `completedChapterIds` + `completedOutlineNodeIds`（用 milestone 是因为旧 `chapter_confirmed` 已存在且不能改）
    - `character_attribute_change` × N — 按 `outline.ending.characterEndStates` 给每个主角写一条终态事件，让 `check_arc_progress_global` 通过
    - `foreshadow_closed` × N — 自动关闭 `foreshadow_opened` 但未关闭的伏笔（`outline.acceptableOpenHooks` 白名单可豁免）
  - 跑完自动 `replay` 重建 `state/current.json`。
  - 提供 `--dry-run` 预演诊断结果与待补事件列表。
  - **幂等**：连续跑两次第二次 `appended=0`。

### 修复

- **`runtime/events.py` replay：把 `completedChapterIds` / `completedOutlineNodeIds` 提升到 snapshot 顶层** —— 此前 runtime 把这两个数组放在 `meta/` 子节点下，但 `spec/schemas/WorldSnapshot.schema.json` 与 `runtime/skills/cross_chapter.py::check_ending_closure` 都期望它们在顶层。现在 replay 会把 `meta/completedXXX` 同时合并到顶层（去重保序），向后兼容旧 events.jsonl 用 `meta/completedXXX` 路径写入。
- **`runtime/stages/deliver.py::_render_character_sheet` 适配 spec character schema** —— 之前只读平铺字段 `ch.role` / `ch.personality` / `ch.voice` / `ch.background` / `ch.goals`，但真实 bible 用的是 `ch.core.{roleInStory, age.stage, occupation, shortDescription, values, goals}` + `ch.modules.{background, personality.bigfive, speech, appearance}` 嵌套结构。现在两种路径都兼容，新增 价值观 / Big Five / 简介 / 职业 行。
- **`character-sheet.md` 故事终态字段** —— `snapshot.characters/<id>` 里的嵌套 dict（例如 `finalState`）此前被原样 dump 成 Python repr `{'endState': '...', ...}`，现已展开为缩进子列表；`None` / 空字典自动跳过；与 bible 重复的字段（id/role/background 等）也跳过避免冗余。

### 新增

- **Runtime Phase 3：全文终审 + 交付（qa + deliver）**——Stage 5 程序化判官 + 可选 LLM 增强，Stage 6 程序化交付 4 个产物。
  - **新增 4 个跨章 skill**（`runtime/skills/cross_chapter.py`，全程序化无 LLM）：
    - `check_ending_closure`：用 `outline.ending` 与 `state/current.json.completedOutlineNodeIds` 对照，校验 ending node、keyNode、characterEndStates 三项达成率，三项均权打分。
    - `check_foreshadow_closure`：扫 `events.jsonl` 的 `foreshadow_opened` / `foreshadow_closed` 配对；`outline.acceptableOpenHooks` 白名单可豁免。
    - `check_arc_progress_global`：检查每个主角是否被任意"弧线推进事件"（`character_attribute_change` / `goal_status_change` / `relationship_label_change` / `knowledge_acquired` / `wealth_level_change` / `social_status_change`）触达至少一次。
    - `check_style_consistency`：从各章 ai-validation 的 `score.overall` 算 stdev，>0.15 视为风格漂移，线性映射到分数。
  - **`runtime/stages/qa.py`**：Stage 5 程序化判官，按 spec/rubrics/final-qa.rubric.md 的 8 维度权重打分，输出 `qa/final-qa.json` (GateDecision) + `qa/final-qa.md`。
    - 接受章节状态 ∈ {CONFIRMED, PERSISTED}（按用户选择 B），无需先全部 persist 就能预览终审。
    - 通过条件：critical=0 AND overall ≥ NOVEL_QA_THRESHOLD（默认 0.80） AND 结局闭合。
    - 未通过时 `nextAction` 自动决策：结局未闭合 / critical>0 → `escalate_to_hitl`；否则 → `retry_same_stage`。
    - 8 个维度数据源全部对接：全文事实一致（critical/must 线性扣分） / 结局可达性（skill） / 人物弧线（skill） / 关系演化（relationship issues 计数） / 伏笔回收（skill） / 整体节奏（pacing issues 反推） / 风格统一（skill） / 主题表达（静态 0.85，留待 Phase 4 LLM）。
    - 落 `bible_revision` 事件含 gateDecisionId。
  - **`runtime/agents/director.py` + `--use-llm-director`**：可选 LLM Director 覆写程序化草稿。
    - 严格只允许覆写 `nextAction` / `retryHint` / `forceHumanIfFailAgain` / `notes`（追加 narrativeReason）；**禁止改 score / pass / issues**（客观数据由程序化判官产）。
    - 安全阀：LLM 想让 critical>0 的也 `proceed`？被强制改成 `escalate_to_hitl`。
    - LLM 失败时静默回退到程序化草稿。
  - **`runtime/agents/cross_chapter_auditor.py` + `--deep`**：可选全文 LLM 跨章一致性扫描（一次 large-tier 调用，输入是各章首 800 + 尾 400 字 + outline + 主角摘要）。
    - 只允许报"跨章"问题（人物突变 / 物品断裂 / 伏笔未收 / 结局偏离 / 主题空白），message 必须点名至少 2 个章节 ID 才算合法。
    - issues 合并到 qa.gate.issues 后**重新计数 + 重算 overall**，critical 触发会反过来覆盖之前的 pass=True。
  - **`runtime/stages/deliver.py`**：Stage 6 全程序化交付，产出 `delivery/` 4 个 markdown：
    - `story.md`：合并所有 manuscript/<ch>.md（剥 frontmatter）+ 书名/类型/篇幅 metadata + 章节目录。
    - `character-sheet.md`：bible/characters + state/current.json.characters 的最终态合并；每角色一节，含背景/性格/声音/目标/故事终态。
    - `timeline.md`：从 events.jsonl 过滤 26 类故事内事件（排除 bible_revision 等元事件），按 storyTime 升序，每行含 storyTime / chapterId / kind / 概述 / 涉及角色。
    - `relationship-graph.md`：mermaid `graph LR` 渲染最终态关系网络（节点取自 characters，边取自 bible/relationships ∪ snapshot.relationships 最新 label） + 关系演化历史表 + 关系明细。
  - **CLI 接入**（`runtime/cli.py`）：
    - `novel-cli qa <project> [--force] [--use-llm-director] [--deep]`：跑全文终审，输出通过/未通过面板 + 阈值 + 报告路径 + retryHint。
    - `novel-cli deliver <project> [--force] [--skip-qa-check]`：交付前硬要求所有章节 PERSISTED + qa pass=True；`--skip-qa-check` 可在 qa 未通过时强制看交付样貌。
    - 阈值控制：`NOVEL_QA_THRESHOLD` env > `project.json.runtime.qaThreshold` > 默认 0.80。
  - **测试覆盖**：
    - `runtime/tests/test_cross_chapter_skills.py`：4 个跨章 skill 的 14 个单元测试，覆盖正常 / 失败 / 白名单 / 数据缺失 / 数据过少等场景。
    - `runtime/tests/test_qa_stage.py`：8 个集成测试，覆盖 pass / fail / 阈值 / 前置校验 / LLM Director 覆写 / LLM Director 安全阀 / Deep 模式追加 issues。
    - `runtime/tests/test_deliver_stage.py`：6 个集成测试，覆盖 4 个产物完整性 / 未 PERSISTED 阻断 / qa 未通过阻断 / `--skip-qa-check` / `--force` / 未跑 qa 阻断。
    - 全套 98 个 runtime 测试通过；`python tests/run_all.py` spec 校验通过；`ruff check runtime/` 0 warning。

- Runtime Phase 2：章节级流水线打通（split → beats → drafting → ai-validation → review → revise → persist），章节状态机贯穿始终。
  - **新增 Agent 类**（继承 `BaseAgent`，每个都 in-prompt 嵌入对应 schema 防 LLM 跑偏）：
    - `runtime/agents/chapter_splitter.py`：把 StoryOutline 拆成 Chapter[]，输出 `chapters/chapters.json`，强制 status=PLANNED。
    - `runtime/agents/beat_planner.py`：按章拆 Beat[]，输出 `beats/<chapterId>.json`，附 conflictHooks / expectedStateDeltas。
    - `runtime/agents/scene_writer.py`：单 beat → SceneDraft 正文（中文），强制 location 用 `loc-XX`、participants 取自 beat。
    - `runtime/agents/character_voicer.py`：单角色意图打磨（被 scene_writer 内部调用）。
    - `runtime/agents/continuity_checker.py`：扫硬规则（fact / time / presence / relationship / goal / age），仅报真实违规——加入"反例 / 正例 + 自检三问"显式防 LLM 把"已检查 OK"塞成 issue；`post_process` 再加运行时关键词过滤双保险。
    - `runtime/agents/style_auditor.py`：风格 7 维评分 + 风格 issues；`_normalize_ref` 强制把 `scene-unknown` / 裸 `para-N` / `scene-ch-XXX` 等异形 ref 归一为 `<sceneId>:para-N` / `<sceneId>:line-N`。
    - `runtime/agents/reviser.py`：按 RevisionBriefItem 修订单 scene，支持 `minor_fix`（±25% 字数）与 `scene_rewrite`（beat.expectedWords ±30%）两种粒度，超限触发 `BaseAgent` 自纠重试。
  - **新增 Skills**：
    - `runtime/skills/deterministic.py`：`length_check`（字数偏差检查，硬阈值 30/50%）、`dialog_ratio_check`（对白比例，含 `monologue_threshold=5%` 独白场景豁免）。
    - `runtime/skills/llm_based.py`：`detect_continuity_issues`、`score_text_style` 两个 LLM 驱动 skill，串接到对应 agent。
  - **新增 Stage**（`runtime/stages/`）：
    - `chapter_split.py`：编排 ChapterSplitterAgent，输出 chapters.json + 落 bible_revision 事件。
    - `beat_planning.py`：编排 BeatPlannerAgent + 状态推进 → BEATS_READY。
    - `drafting.py`：按 beat 顺序逐场景调 SceneWriterAgent → 状态推进 DRAFTING_DONE；落盘 `scene-XX.json` + `.draft.md`。
    - `ai_validation.py`：四个 skill 并行扫一章每 scene，按 critical / must / style.overall 三个阈值给出 GateDecision；通过 → AI_VALIDATED，不通过 → ESCALATED_TO_HUMAN；产出 `ai-validation.json` + `.md`。
    - `review_form.py`：纯 IO（无 LLM）的 review-form.md 渲染 / 解析；overall_intent ∈ {accept, request_revision, abort}。
    - `_session.py`：纯 Python 的 ReviewSession 协调器，承担 ReviewerLiaisonAgent MVP 职责；含 `apply_human_action` 状态转换 + `issues_to_revision_brief` 转换。
    - `review.py`：HITL 三模式（repl / editor / stop-resume）入口；accept 时落 `chapter_confirmed` 事件并推 chapter → CONFIRMED；request_revision → HUMAN_REQUESTED_REVISION；abort → ESCALATED_TO_HUMAN。
    - `revision.py`：按 RevisionBrief 修订；**revise 前先把当前 draft 归档到 `drafts/<ch>/revisions/v<N>/`**（防止数据丢失），再写新版到主目录；完成后状态回到 DRAFTING_DONE 让用户重新跑 validate-chapter。
    - `persist.py`：CONFIRMED 章节 → `manuscript/<chapter>.md`（YAML frontmatter + 正文 + `◆ ◆ ◆` 场景分隔符）+ `manuscript/<chapter>.meta.json` + 自动重建 `manuscript/INDEX.md` 全书目录；状态推进 PERSISTED。
    - `_chapter_state.py`：集中状态机 helper（`set_status` / `safe_set_status`），切到 CONFIRMED / PERSISTED 时自动落 `confirmedAt` / `persistedAt`。
  - **CLI 新增命令**（`runtime/cli.py`）：`split`、`beats`、`chapter`（drafting + 自动 ai-validation）、`validate-chapter`、`review --mode repl|editor|stop|resume`、`revise`、`persist`。
  - **章节状态机 wire-up**：`chapter.status` 全链路 `PLANNED → BEATS_READY → DRAFTING_DONE → AI_VALIDATED →（review accept）→ CONFIRMED → PERSISTED`；revise 把状态回拉到 DRAFTING_DONE 形成自检-修订循环。
  - **测试**（`runtime/tests/`）：新增 `test_skills.py`（length / dialog_ratio + `_normalize_ref` 归一化）、`test_review.py`（review-form round-trip + ReviewSession 状态转换 + issues→brief）、`test_revision.py`（粒度判定 + scene id 解析 + ReviserAgent 字数约束）、`test_chapter_state.py`（状态机 helper + persist 端到端）、`test_phase2_smoke.py`（mock LLM 跑完整 split→persist 链路）。
- Runtime Phase 1：可执行运行时 `runtime/`，让作者填好 key 之后能用 `novel-cli` 跑流水线。
  - **A 路径产物**（零代码，AI 客户端集成）：
    - `AGENTS.md`：通用 AI 客户端协议文件（Cursor / Claude Code / Cline / Codex / OpenCode 等都读这个文件）；声明角色映射 / 必读 spec / 7 条硬规则 / 默认工作流。
    - `.env.example`：6 个 provider 的 key 占位 + base_url + 模型默认值。
    - `docs/setup-llm.md`：6 个 provider（DeepSeek / 通义 / 智谱 / Moonshot / OpenAI / Anthropic）的注册、拿 key、填法、模型选择、本地模型（Ollama / LM Studio）接入。
    - `docs/setup-ai-client.md`：Cursor / Claude Code / Cline / Cherry Studio / Codex CLI 等的 5 步设置指引；AI 客户端 vs CLI 对比；常见翻车场景与防御 prompt。
  - **B 路径产物**（Python CLI，命令名 `novel-cli`）：
    - `pyproject.toml`：声明 `novel-cli` 入口与依赖（typer / rich / httpx / pydantic / jsonschema / pyyaml / tenacity / python-dotenv）。
    - `runtime/cli.py`：8 个实装命令（`init` / `doctor` / `new` / `intake` / `prepare` / `snapshot` / `events` / `validate`）+ 6 个 Phase 2/3 stub。
    - `runtime/config.py`：`.env` + `project.json` 加载；6 provider 默认 base_url / 模型映射；`write_env_file` 保留注释式覆写。
    - `runtime/llm/`：按 `spec/llm-contract.md` 实现 `ChatRequest / ChatResponse / ResponseFormat / ChatMetadata`；`OpenAICompatAdapter` 覆盖 5 个 OpenAI 兼容 provider；`AnthropicAdapter` 走 Messages API 原生；`LLMClient` dispatch + tenacity 重试 + trace hook。
    - `runtime/llm/tier_map.py`：`(tier, purpose)` → `(provider, model)` 解析；支持 `project.json.llm.providerByPurpose / providerByTier / tiers.<tier>.model` 三级 override。
    - `runtime/validators.py`：基于 `Draft202012Validator + RefResolver` 解析 `spec/schemas/` 下的 $ref 互引；`parse_json_from_llm` 鲁棒提取（围栏代码块 / 文字包裹 / 平衡括号）。
    - `runtime/events.py`：按 `spec/orchestrator/event-replay.md` 实装 `events.jsonl` 追加 + 全量重放 → `WorldSnapshot`；支持 7 种 consequence op（set / merge / add / remove / inc / mul / relation_update）。
    - `runtime/trace.py`：按 `spec/llm-contract.md` 第八节实装 `<projectRoot>/trace/<date>/<agent>/<callId>.json` 落盘。
    - `runtime/agents/`：`BaseAgent` 类（prompt 拼装 + LLM 调用 + JSON 解析 + schema 二次校验 + 自动让 LLM 修复一次）+ 5 个 Stage 0/1 Agent（intake / world-builder / character-designer / plot-architect / style-curator）。
    - `runtime/stages/`：`intake` + `preparation` 编排（落盘 + 事件追加 + 跨步骤产物传递）。
    - `runtime/tests/`：mock LLM fixture + smoke test（intake schema 修复重试 / 事件回放 round-trip / config 加载 / `parse_json_from_llm` 鲁棒性 / `write_env_file` 注释保留）。
    - `runtime/README.md`：运行时层的开发者文档；Phase 1 进度与下阶段路线图。
- 同步修订：
  - 根 `README.md`：新增「路径 A：AI 客户端 / 路径 B：novel-cli / 路径 C：纯手工」三条快速上手；仓库结构图加入 `runtime/` / `AGENTS.md` / `.env.example` / `pyproject.toml`；进度表新增 Runtime Phase 1-4 行。
  - `.gitignore`：加 `.env` 屏蔽（防止 key 泄漏）+ Python 运行时缓存（`__pycache__/` / `.pytest_cache/` / `.mypy_cache/` / `.ruff_cache/` / `*.egg-info/`）。

### 设计要点

- **强隔离**：`novel-cli` 只读写 `my-novels/<project>/` 下文件，不修改 `spec/` / `extensions/` / `templates/` / `examples/`；与现有静态测试集 100% 兼容。
- **Provider 中立**：6 provider 中 5 个走 OpenAI 兼容协议（一份代码全打通），Anthropic 单独走原生 Messages API；兼容任何 OpenAI 兼容 endpoint（OpenRouter / SiliconFlow / Ollama / LM Studio / vLLM 等）。
- **错误归一**：7 类 LLM 错误（AUTH / RATE_LIMIT / TIMEOUT / CONTENT_FILTER / PARSE / SCHEMA / UNKNOWN）→ 仅 retryable=True 的错误参与 tenacity 指数回退重试。
- **Schema 自愈**：LLM 输出不符合 schema 时，BaseAgent 自动追加修复提示让 LLM 重新输出一次（符合 `spec/llm-contract.md` 第五节约定）。
- **HITL 不破例**：当前 Phase 1 不实装章节级 HITL，但 `project.json.hitl.enabled=true` 默认保留；Phase 2 实装时严格遵守"AI 自检通过后停下等用户"。

- 作者引导手册 `docs/` + 脚手架脚本 `scripts/`：
  - `docs/getting-started.md`：5–10 分钟极速上手，覆盖项目创建、AI/作者分工、按对象分篇导航。
  - `docs/README.md`：文档总览与索引（作者 / 开发者 / 扩展作者三条路径）。
  - `docs/authoring/`（10 篇按对象拆分，每篇统一三段式：是什么 / 用 AI 操作 / 手动编辑 + 常见坑）：`project-setup.md`、`world.md`、`characters.md`、`relationships.md`、`outline-and-subplots.md`、`chapters-and-beats.md`、`events.md`、`style.md`、`hitl.md`、`extensions.md`。
  - `docs/reference/`：`ai-prompts-cookbook.md`（8 大类 prompt 模板集，含初始化 / Bible / 章节循环 / 局部修补 / 终审 / 自检 / 配置 / 调试）、`rules-catalog.md`（38 条规则索引）、`faq.md`（21 条常见问题）。
  - `scripts/new-novel.sh`：脚手架脚本，在 `my-novels/<id>/` 下生成最小骨架、最小可用 `project.json`、独立 git 仓库。
  - `scripts/README.md`：脚本说明。
- 同步修订：
  - `README.md`：顶部增「快速上手」区块，区分作者路径与开发者路径；仓库结构图加入 `docs/` 与 `scripts/`；进阶阅读保留开发者深入材料。
- 仓库初始化。
- B1 基础规范：
  - 根文件：`README.md`、`CHANGELOG.md`、`VERSIONING.md`、`.gitignore`、`my-novels/` 占位。
  - 规范文档：`spec/overview.md`、`spec/pipeline.md`、`spec/extensions.md`、`spec/llm-contract.md`、`spec/storage-contract.md`、`spec/multi-tenant.md`、`spec/isolation.md`、`spec/persistence.md`、`spec/project-layout.md`、`spec/hitl-protocol.md`。
  - 全部 JSON Schema：`Project`、`StoryBrief`、`WorldSetting`、`Character`、`Relationship`、`Goal`、`StoryOutline`、`StyleProfile`、`Chapter`、`Beat`、`SceneDraft`、`Event`、`WorldSnapshot`、`Issue`、`GateDecision`、`RevisionBrief`、`ReviewSession`。
  - 扩展 manifest 模式：`spec/extension-manifest.schema.json`。
- B2 Agents / Skills / Rules / Rubrics / Prompts / Templates / 内置扩展：
  - 14 份 Agent 规范：`intake`、`world-builder`、`character-designer`、`plot-architect`、`style-curator`、`chapter-splitter`、`beat-planner`、`scene-writer`、`character-voicer`、`continuity-checker`、`style-auditor`、`reviser`、`reviewer-liaison`、`director`。
  - 13 个 Skill 规范（每个一个目录）：`extract_brief`、`generate_character_arc`、`evolve_traits`、`evolve_relationship`、`summarize_event`、`query_world_snapshot`、`retrieve_style_examples`、`score_text_style`、`detect_continuity_issues`、`split_chapters`、`parse_human_feedback`、`pace_check`、`voice_consistency_check`。
  - 10 条规则（YAML）：6 条硬规则 `R-FACT-01`、`R-TIME-01`、`R-PRESENCE-01`、`R-REL-01`、`R-GOAL-01`、`R-AGE-01` + 4 条软规则 `S-STYLE-01`、`S-DIALOGUE-01`、`S-PACE-01`、`S-POV-01`。
  - 5 份评分量表：`preparation`、`chapter-split`、`scene-draft`、`style-fit`、`final-qa`。
  - 14 份 Agent 系统提示模板（与 Agent 一一对应）。
  - 4 份人类可读模板：`story-bible.tmpl.md`、`chapter-card.tmpl.md`、`beat-sheet.tmpl.md`、`revision-brief.tmpl.md`。
  - 8 个角色模块扩展：`ext.character.base`、`ext.character.background.standard`、`ext.character.personality.bigfive`、`ext.character.personality.mbti`、`ext.character.appearance`、`ext.character.speech-habits`、`ext.character.arc.three-stage`、`ext.character.trajectory.branches`。
  - 3 个风格档案扩展：`ext.style.campus-fresh`、`ext.style.cold-restrained`、`ext.style.witty-colloquial`。
- B3 编排器接口规范 + 参考示例 + 测试集：
  - 编排器规范：`spec/orchestrator/overview.md`、`state-machine.md`、`extension-loader.md`、`agent-runtime.md`、`event-replay.md`、`trace.md`、`errors.md`（+ `_README.md`）；以伪代码定义编排器契约，不绑定语言。
  - 参考示例：`examples/short-story-001/`（《教室最后一排》校园群像短篇，3 章 / 3 主要角色 / 骨架级填充），完整目录：`project.json`、`bible/`、`chapters/`、`beats/`、`drafts/`、`manuscript/`、`state/`（events.jsonl + current.json + snapshots + decisions）、`reviews/`（含 1 章完整 HITL ReviewSession + 修订）。
  - 测试集：`tests/`，Python + `pyyaml` + `jsonschema`：
    - `test_schemas.py`：全部 17 个 schema 元校验 + 每个 schema 的 valid / invalid fixture。
    - `test_extensions.py`：全部 manifest.json 校验。
    - `test_cross_ref.py`：Agent ↔ Skill / Rule / Prompt 路径一致性、Extension dependsOn 与 provides 引用、ID 与文件名对齐。
    - `test_example.py`：对参考示例做整 Project 全字段校验 + 跨文件一致性（events.jsonl 单调、chapter.PERSISTED ↔ current.completedChapterIds 对齐、keyNode 全部完成、beat / scene / draft / review 引用闭合）。
    - `run_all.py`：一键跑全集。
- 同步修订：3 份风格扩展的 `data/profile.json` 字段对齐 `StyleProfile.schema.json`（修正了原本不合规的 enum 值与字段名）。
- L2 长篇基础 + 内容安全：
  - Event.schema.json kind enum 新增 **13 个**：`offscreen_event`、`time_skip`、`location_travel`、`age_progression`、`character_introduced`、`character_exit`、`subplot_started`、`subplot_resolved`、`world_state_change`、`wealth_level_change`、`social_status_change`、`possession_acquired`、`possession_lost`。
  - Schema 字段扩充（全部 optional，向后兼容）：
    - `WorldSetting.places[].connections` 旅行图（mode + duration + conditions）；
    - `StoryOutline.subplots[]` 副线（throughline / involvedCharacters / expectedChapterSpan / priority）；
    - `StoryOutline.acceptableOpenHooks[]` 终审开放伏笔白名单；
    - `Character.core.status` ∈ {alive, dead, missing, retired, incapacitated}，默认 alive；
    - `Chapter.subplotsTouched` 与 `Beat.subplotsTouched` 副线推进追踪。
  - 4 条新硬规则：`R-LONGFORM-CHRONOLOGY-01`、`R-OFFSCREEN-EVENTS-01`、`R-LOCATION-TRAVEL-01`、`R-DEATH-PERMANENCE-01`。
  - 6 条新软规则：`S-RELATIONSHIP-DECAY-01`、`S-SUBPLOT-INTERLEAVING-01`、`S-CHAPTER-ARC-PROGRESS-01`、`S-WORLDBUILDING-DRIP-01`、`S-CHAPTER-LENGTH-BALANCE-01`、`S-FORESHADOW-CADENCE-01`。
  - 内容安全 3 条硬规则：`R-CONTENT-RATING-01`、`R-COPY-AVOIDANCE-01`、`R-PII-LEAKAGE-01`。
  - 6 个新 Skill：`detect_offscreen_gaps`、`check_location_travel`、`compute_relationship_decay`、`check_subplot_interleaving`、`compute_arc_progress`、`detect_worldbuilding_drip`。
  - 内容安全 2 个新 Skill：`check_content_safety`（含评级 + PII）、`check_copy_similarity`（n-gram + 段落余弦）。
  - 3 个 Skill 扩充：`check_identity_invariants`（加 R-DEATH-PERMANENCE-01 检测）、`track_foreshadow`（加 S-FORESHADOW-CADENCE-01 窗口扫描）、`detect_continuity_issues`（加 R-LONGFORM-CHRONOLOGY-01 跨章时间分支）。
  - 新增 Agent：`longform-continuity-auditor` + 对应 prompt 模板；专门承担长篇全篇 / 跨章窗口 / 增量 三种模式的一致性审计。
  - pipeline.md 新增第七节「长篇分支」：覆盖 preparation / chapter-split / drafting / ai-validation 增量、新增 Stage 4.5 跨章窗口扫描、Stage 5 终审增量、长篇章节状态机扩展、运行时常量补充。
  - Agent wire-up：
    - `continuity-checker`：12 硬 + 2 软 + 9 Skill → 15 硬 + 2 软 + 10 Skill；
    - `style-auditor`：15 软 + 7 Skill → 15 软 + 1 硬（R-COPY-AVOIDANCE-01）+ 8 Skill；
    - `scene-writer`：10 规则 → 13 规则；
    - `reviser`：9 规则 + 4 Skill → 13 规则 + 6 Skill。
  - 索引同步：`spec/rules/_README.md`、`spec/skills/_README.md`。
- L1 短篇质量优化（软规则增强）：
  - 6 条新软规则：`S-PARA-LEN-01` 段落长度分布、`S-NARRATIVE-MODE-01` 叙述模式与人称一致性（替代原 `S-TENSE`，更贴中文实情；同时承担人称横跳检测，与 `S-POV-01` 互补）、`S-EMOTION-CALIBRATION-01` 情绪强度与表演强度匹配、`S-DESCRIPTION-DENSITY-01` 描写密度（防长描写堵塞）、`S-OPENING-VARIETY-01` 场景 / 章节开篇多样性、`S-PUNCT-01` 标点风格匹配。
  - 2 个新 Skill：`check_emotion_calibration`（同时挂到 `continuity-checker`）、`detect_opening_variety`（仅 `style-auditor`）。
  - 现有 `score_text_style` SKILL.md 输出字段扩充：新增 4 个 dimension（`paragraph_length` / `narrative_mode` / `description_density` / `punctuation_style`）+ `stats` 字段，承担 4 条 L1 软规则的检测责任，无需独立新 Skill。
  - 联接：`style-auditor` 覆盖到 15 条软规则 + 7 个 Skill；`continuity-checker` 覆盖到 12 硬 + 2 软规则 + 9 个 Skill。
  - 索引同步：`spec/rules/_README.md`、`spec/skills/_README.md`。
- L0 规则扩充（短篇必需）：
  - `Event.schema.json` 的 `kind` enum 新增 6 个基础事件类型：`goal_status_change`、`relationship_label_change`、`secret_revealed`、`foreshadow_opened`、`foreshadow_closed`、`knowledge_acquired`。
  - 7 条新硬规则：`R-VOICE-01` 角色台词与声音一致性、`R-KNOWLEDGE-01` 角色知识边界、`R-CAUSAL-01` 因果完整性、`R-TABU-01` 世界禁忌、`R-WORLD-RULE-01` 世界特殊规则、`R-IDENTITY-01` 角色身份不变量、`R-NAME-01` 命名一致性。
  - 6 条新软规则：`S-LEX-01` 词汇偏好与禁用、`S-SENSORY-01` 感官多样性、`S-METAPHOR-01` 比喻 / 修辞密度区间、`S-CLICHE-01` 陈词滥调与网络流行语、`S-SHOW-NOT-TELL-01` 动作呈现 vs 直接告诉、`S-CHEKHOV-01` 契诃夫之枪（伏笔回收）。
  - 8 个新 Skill：`check_knowledge_leakage`、`check_causal_chain`、`check_world_constraints`、`check_identity_invariants`、`check_naming_consistency`、`detect_sensory_balance`、`detect_cliche`、`detect_show_not_tell`、`track_foreshadow`。
  - 联接：`continuity-checker`（覆盖到 12 条硬规则 + 1 条软规则 + 6 个新 Skill）、`style-auditor`（覆盖到 9 条软规则 + 3 个新 Skill）、`character-voicer`、`scene-writer`、`reviser` 的 `rules` / `skills` 列表一并补全。
  - 索引同步：`spec/rules/_README.md` 与 `spec/skills/_README.md`。

---

## 版本规划

- **0.1.x**：B1 + B2 + B3 全部完成后的首个可用版本，覆盖短篇小说全流程。
- **0.2.x**：长篇支持（章节嵌套、跨章伏笔追踪）。
- **0.3.x**：多线并行写作（Scheduler、Merger）。
- **0.4.x**：结局倒推规划与中途改结局。
- **1.0.x**：API 稳定承诺；任何破坏性变更需走废弃期。
