# 编排器 总览

## 1. 编排器是什么

编排器（Orchestrator）是把 `novel-template` 中规范变为可执行流程的中间层。它的输入是一个 Project 目录，输出是同一个 Project 目录中追加的产物（Bible / chapters / drafts / state / reviews / manuscript）。

编排器**不是**：

- 不是 LLM Provider：它依赖外部注入的 `LLMClient`（见 `spec/llm-contract.md`）；
- 不是存储引擎：它依赖外部注入的 `Storage`（见 `spec/storage-contract.md`），MVP 默认是文件系统；
- 不是 UI：它不渲染任何界面，HITL 交互通过 `ReviewerLiaison` 回调来完成。

## 2. 外部接口（最小集）

调用方需要实现的接口（语言无关，用伪代码表达）：

```
interface Orchestrator {
  // 加载已有 Project 或为新 Project 完成初始化
  open(projectRoot: string): Promise<ProjectHandle>

  // 推进到指定阶段，可省略 toStage 表示推进到结束
  run(handle: ProjectHandle, options?: {
    toStage?: StageId
    chapterId?: string         // 仅推进到该章节为止
    dryRun?: boolean
    onHumanReview?: (ctx: HumanReviewContext) => Promise<HumanAction>
    onProgress?: (evt: ProgressEvent) => void
  }): Promise<RunResult>

  // 单独触发某个阶段（用于调试 / 修订）
  runStage(handle: ProjectHandle, stageId: StageId, scope?: StageScope): Promise<GateDecision>

  // 关闭并释放锁
  close(handle: ProjectHandle): Promise<void>
}
```

依赖注入项（构造编排器时传入）：

```
interface OrchestratorDeps {
  llm: LLMClient                        // spec/llm-contract.md
  storage: Storage                      // spec/storage-contract.md
  clock?: () => string                  // 返回 ISO 时间，默认系统时间
  rng?: () => number                    // 0-1 浮点，默认 Math.random
  logger?: Logger
  hooks?: OrchestratorHooks             // 可观测点（trace / 指标 / 中断）
}
```

## 3. 与 SDK 的关系

`novel-template` 本身**只发布规范**。具体的 SDK 包（如假想的 `@novel-template/sdk-ts` 或 `novel_template` Python 包）应：

- 实现本目录定义的接口；
- 提供 LLMClient / Storage 的默认实现；
- 暴露 CLI（`novel-template run <projectRoot>`）。

模板仓库本身只校验示例 + 规范一致性，不发布运行时。

## 4. 流水线宏观流程

```
StoryBrief (intake)
    │
    ▼
preparation —— gate-preparation ──┐
    │                              │
    ▼                              │  retry / hitl
chapter-split —— gate-chapter ────┤
    │                              │
    ▼                              │
loop over chapters:
    beat-planning —— gate-beats ──┤
        │                          │
        ▼                          │
    drafting (并行 N 场景)         │
        │                          │
        ▼                          │
    ai-validation —— gate-ai ─────┤
        │                          │
        ▼                          │
    hitl (await human)             │
        │                          │
        ├── accept ──► chapter PERSISTED
        └── request_revision ──► revision ──► back to ai-validation
    │
    ▼
qa —— gate-final ─────────────────┘
    │
    ▼
done
```

每一层 Gate 失败都可能触发 retry 或 escalate_to_hitl，详见 `errors.md`。

## 5. 编排器的"不变量"

编排器**必须**保证以下不变量。违反任意一条意味着实现有缺陷：

- **I-O1（事件单调）**：`state/events.jsonl` 中事件按 realIndex 单调递增，无空缺；
- **I-O2（快照可还原）**：从 events.jsonl 重放生成的 WorldSnapshot 必须与 `state/current.json` 一致；
- **I-O3（Bible 不被悄悄改）**：写入 `bible/` 的任何修改都对应一条 `bible_revision` 事件；
- **I-O4（Chapter 状态对齐）**：`chapters/chapters.json` 中各章 status 必须与 `state/current.json.completedChapterIds` 对齐；
- **I-O5（HITL 不可绕过）**：任何 `confirmedAt` 字段都必须有对应的 `chapter_confirmed` 事件，且该事件的 `actor.kind == "human"` 或编排器策略明确允许 AI 自动确认（不推荐）；
- **I-O6（扩展隔离）**：扩展只能写它在 `provides.fields` 中声明的路径，任何越权写入应被拒绝；
- **I-O7（Project 隔离）**：编排器一次只能持有一个 Project 的写锁，且不持有跨 Project 共享变量（见 `spec/isolation.md`）。

## 6. 与既有规范的关系索引

| 文档 | 关系 |
|---|---|
| `spec/pipeline.md` | 编排器执行的阶段列表与 Gate 条件 |
| `spec/hitl-protocol.md` | 编排器与人类的交互协议 |
| `spec/persistence.md` | 编排器的落盘与重放协议 |
| `spec/isolation.md` | 编排器必须强制执行的硬性隔离约束 |
| `spec/multi-tenant.md` | 跨 Project 并发的语义 |
| `spec/extensions.md` | 扩展的注册形态（编排器加载时的输入） |
| `spec/llm-contract.md` | 编排器调用 LLM 的契约 |
| `spec/storage-contract.md` | 编排器对存储的契约 |
