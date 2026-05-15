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
