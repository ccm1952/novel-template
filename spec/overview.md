# 规范总览

> 当前规范版本：`0.1.0`（开发中）

`novel-template` 是一套**面向 AI 调用方的小说写作框架规范**。它不提供任何具体的运行时实现，而是用 Markdown + JSON Schema 描述：

- 小说写作分几个阶段；
- 每个阶段需要哪些 Agent；
- 每个 Agent 的输入 / 输出契约；
- 每个阶段进入下一阶段前必须通过哪些校验；
- 角色、世界观、关系等核心数据的形态；
- 如何通过扩展机制向框架注入新的能力。

任何 AI 工作流只要按本规范读写数据、调用 LLM，就能产出一致、可校验、可审计的小说作品。

---

## 一、定位边界

| 框架是什么 | 框架不是什么 |
|---|---|
| 写作流程契约 | 写作引擎本身 |
| 数据格式标准 | 数据库 |
| Agent / Skill 接口规范 | 模型调用器 |
| 扩展机制定义 | 插件市场 |
| 可读可验证的产物形态 | 自动出版工具 |

调用方负责实现：

- 编排器（按 pipeline 调度 Agent）；
- LLM 客户端（实现 `spec/llm-contract.md` 定义的接口）；
- 存储后端（实现 `spec/storage-contract.md` 的抽象，MVP 即文件系统）；
- 与人类作家的交互界面（用于 HITL）。

本规范保证：只要调用方实现满足契约，就能在不同 AI 工具之间无缝迁移同一部小说。

---

## 二、核心概念与术语

### Project（小说项目）

一部小说的全部状态构成一个 Project。一个 Project 对应文件系统上的一个目录，目录结构详见 [`project-layout.md`](project-layout.md)。多个 Project 之间**严格隔离**，详见 [`isolation.md`](isolation.md)。

### Stage（阶段）

写作流水线被划分为若干阶段。每个阶段有明确的输入、产物与 Gate（验收门）。详见 [`pipeline.md`](pipeline.md)。

### Gate（验收门）

阶段之间的强制校验点。一个阶段的产物必须通过本阶段所有 Validator 才能进入下一阶段。

### Agent（智能体）

承担某个阶段、某项产出职责的角色。每个 Agent 都有：

- 唯一 ID（如 `chapter-splitter`）；
- 所属阶段；
- 输入 / 输出 JSON Schema；
- 系统提示模板；
- 可调用的 Skill 列表；
- 必须遵守的 Rule 列表；
- 产出前的自检项。

Agent 的形态描述放在 `spec/agents/`（B2 阶段引入），其执行逻辑由调用方实现。

### Skill（技能 / 原子能力）

可独立调用、跨 Agent 复用的原子能力，类似 Cursor SKILL.md 的形态。每个 Skill 是一个"函数式 prompt 包"，声明输入输出 JSON Schema。详见 `spec/skills/`（B2 阶段引入）。

### Rule（规则）

写作过程中的约束。分三类：

- **硬规则**（`R-*`）：违反必拒，无法被扩展覆盖。
- **软规则**（`S-*`）：违反扣分，由 Director 决定是否重写；可被 Project 覆盖严重级或禁用。
- **用户偏好**：人称、时态、敏感内容尺度等。

Rule 用声明式 YAML 表达，由 Validator 引擎解释执行。

### Extension（扩展）

任何对核心 schema、Agent、Skill、Rule、风格、阶段的扩充与替换。统一通过 manifest 注册。详见 [`extensions.md`](extensions.md)。

### Story Bible（故事圣经）

准备阶段的全部产物的合称：`WorldSetting` + `Character[]` + `Relationship[]` + `StoryOutline` + `StyleProfile`。它是写作中所有 Agent 共享的不可变（除非显式修订）参考。

### Event（事件）& WorldState（世界状态）

写作过程是事件源驱动的：每个被 CONFIRMED 的场景会被抽取为结构化 `Event`，按时间顺序追加到 `state/events.jsonl`。任意时刻的 `WorldSnapshot` 都可以由事件日志重放得出。这保证了：

- 改结局 / 插入角色 / 修订章节都可被回放；
- 任何时刻都能问出"此刻 X 角色在哪、与 Y 关系如何"。

### HITL（Human-in-the-Loop，人工介入）

以章节为最小审稿单位的人工讨论 + 确认机制。AI 写完一章并自检通过后，进入审稿循环：人类可以接受、拒绝、要求修订或多轮讨论。只有 CONFIRMED 状态的章节会被写入 `state/events.jsonl` 与 `manuscript/`。详见 [`hitl-protocol.md`](hitl-protocol.md)。

---

## 三、数据流总览

```
用户自然语言需求
        │
        ▼
   ┌─────────────┐
   │  Intake     │ → StoryBrief
   └─────────────┘
        │
        ▼
   ┌──────────────────────────────────────────────┐
   │  Preparation                                 │
   │   WorldBuilder + CharacterDesigner +         │ → Story Bible
   │   PlotArchitect + StyleCurator               │
   └──────────────────────────────────────────────┘
        │
        ▼
   ┌─────────────────┐
   │ ChapterSplitter │ → Chapter[]
   └─────────────────┘
        │
        ▼
   ┌─────────────────┐
   │ BeatPlanner     │ → Beat[] (per chapter)
   └─────────────────┘
        │
        ▼
   循环每章：
   ┌─────────────────────────────────────────────────┐
   │ SceneWriter + CharacterVoicer (per scene)       │
   │  → SceneDraft                                   │
   │ ContinuityChecker + StyleAuditor                │
   │  → Issue[]   ──┐                                │
   │ Reviser (按需循环) ◄┘                            │
   │ ReviewerLiaison (人工讨论) → CONFIRMED / 拒绝    │
   │  → 抽取 Event → 追加 state/events.jsonl         │
   │  → 持久化到 manuscript/                          │
   └─────────────────────────────────────────────────┘
        │
        ▼
   ┌─────────────┐
   │  QA         │ → 全文一致性 / 风格 / 节奏报告
   └─────────────┘
        │
        ▼
   ┌─────────────┐
   │  Delivery   │ → 成稿 + 资产包
   └─────────────┘
```

---

## 四、阅读路径建议

| 你的角色 | 推荐阅读顺序 |
|---|---|
| 我想了解整体设计 | `overview.md` → `pipeline.md` → `project-layout.md` |
| 我要实现一个调用方 | `llm-contract.md` → `storage-contract.md` → `pipeline.md` → `schemas/` → `hitl-protocol.md` |
| 我要写一个扩展 | `extensions.md` → `extension-manifest.schema.json` → `spec/agents/` 与 `spec/skills/`（B2 引入后） |
| 我要按规范创作一部小说 | `project-layout.md` → `my-novels/README.md` → `schemas/Project.schema.json` |

---

## 五、各文档定位一览

| 文档 | 定位 |
|---|---|
| [overview.md](overview.md) | 本文。框架定位、术语、阅读路径 |
| [pipeline.md](pipeline.md) | 阶段流水线、Gate、章节状态机 |
| [extensions.md](extensions.md) | 扩展机制、manifest、冲突合并 |
| [extension-manifest.schema.json](extension-manifest.schema.json) | 扩展 manifest 的 JSON Schema |
| [llm-contract.md](llm-contract.md) | 调用方需实现的 LLM 抽象接口 |
| [storage-contract.md](storage-contract.md) | 调用方需实现的存储抽象 |
| [multi-tenant.md](multi-tenant.md) | 多项目并发与资源限制 |
| [isolation.md](isolation.md) | 强隔离原则与硬约束 |
| [persistence.md](persistence.md) | 文件持久化、事件源、重放、版本迁移 |
| [project-layout.md](project-layout.md) | 单部小说的目录结构 |
| [hitl-protocol.md](hitl-protocol.md) | 章节级人工审稿协议 |
| [schemas/](schemas/) | 所有数据契约 |
