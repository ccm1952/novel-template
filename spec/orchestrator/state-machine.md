# 状态机汇总

本文档把分散在 `pipeline.md`、`hitl-protocol.md` 中的状态机收拢到一处，作为编排器实现的单一参考。共有三类状态机：

1. **Project 整体状态**：当前 Project 进行到哪一阶段
2. **Stage 状态**：单次 Stage 执行的生命周期
3. **Chapter 状态**：单个章节的生命周期（最复杂、含 HITL）

---

## 1. Project 状态机

```
NEW ──► PREPARING ──► CHAPTERS_PLANNED ──► WRITING ──► QA ──► DONE
                                              │
                                              ▼
                                          ABORTED
```

| 状态 | 含义 | 进入条件 |
|---|---|---|
| `NEW` | 仅有 `project.json`；尚未运行任何阶段 | 调用 `open()` 且未发现 bible/ |
| `PREPARING` | intake / preparation 阶段进行中 | 已有 brief 但未通过 `gate-preparation` |
| `CHAPTERS_PLANNED` | 已通过 chapter-split gate，开始章节级写作 | `chapters/chapters.json` 全部 PLANNED |
| `WRITING` | 至少 1 章进入 BEATS_READY 之后的状态 | — |
| `QA` | 所有章节都 PERSISTED，进入终审 | `completedChapterIds.length == chapters.length` |
| `DONE` | 通过 `gate-final` | — |
| `ABORTED` | 用户主动中止 / 终审不通过且不再重试 | 用户调用 abort 或 retry 用尽 |

Project 状态字段持久化在 `state/current.json.projectStatus`。

---

## 2. Stage 状态机

每次 `runStage(stageId, scope)` 内部走如下生命周期：

```
START ─► EXECUTING ─► GATE ─► (pass) DONE
                       │
                       └──► (fail, retry < max) RETRY ─► EXECUTING
                       │
                       └──► (fail, retry >= max) ESCALATED_TO_HITL
                       │
                       └──► (abort) ABORTED
```

| 状态 | 含义 |
|---|---|
| `START` | 拿到输入、加锁、初始化 trace |
| `EXECUTING` | 调用对应 Agent（可并行多个 sub-agent） |
| `GATE` | 跑 validators、director 出 `GateDecision` |
| `RETRY` | 准备重试，递增 retryCount |
| `ESCALATED_TO_HITL` | 把任务挂起，等待人类介入 |
| `DONE` | Gate 通过，写入产物，写一条 `<stage>_committed` 事件（可选） |
| `ABORTED` | 用户主动中止 |

Stage 不需要持久化中间状态。每次 `runStage()` 都是原子的：要么成功落盘、要么不写盘（除 trace 外）。

---

## 3. Chapter 状态机（含 HITL）

这是最复杂的一个，全部状态都持久化在 `chapters/chapters.json[i].status`。

```
PLANNED ──► BEATS_READY ──► DRAFTING_DONE ──► AI_VALIDATED ──► AWAITING_HUMAN
                                                                    │
            ┌───────────────────────────────────────────────────────┤
            │ humanAction.kind == "accept"
            ▼
        CONFIRMED ──► PERSISTED
            ▲
            │
            │ humanAction.kind == "request_revision"
            │ ◄── REVISING ◄── HUMAN_REQUESTED_REVISION
            │                          ▲
            │                          │ humanAction.kind == "discuss"
            │                          ▼
            │                  HUMAN_DISCUSSING ─┘
            │
            └── humanAction.kind == "abort" ──► ABORTED
            
            ESCALATED_TO_HUMAN（来自任何 AI 阶段失败）──► AWAITING_HUMAN
```

### 3.1 状态枚举与编排器责任

| 状态 | 进入条件 | 编排器要做的事 |
|---|---|---|
| `PLANNED` | ChapterSplitter 输出 | 无 |
| `BEATS_READY` | BeatPlanner 通过 gate-beats | 准备 Drafting |
| `DRAFTING_DONE` | 全部场景生成完毕 | 启动 ai-validation |
| `AI_VALIDATED` | gate-ai-validation 通过 | 进入 HITL（除非 HITL 关闭） |
| `AWAITING_HUMAN` | 等待 humanAction | 创建 / 更新 ReviewSession，调用 `onHumanReview` 回调 |
| `HUMAN_DISCUSSING` | humanAction.kind=discuss | 追加消息，等待新 humanAction |
| `HUMAN_REQUESTED_REVISION` | humanAction.kind=request_revision | 写入 RevisionBrief，转 REVISING |
| `REVISING` | Reviser 启动 | 执行修订，回到 ai-validation |
| `CONFIRMED` | humanAction.kind=accept | 准备落盘（两阶段 commit） |
| `PERSISTED` | events.jsonl + manuscript 都写入 | 更新 chapters.json + current.json |
| `ESCALATED_TO_HUMAN` | AI 阶段重试用尽 | 直接进 AWAITING_HUMAN |
| `ABORTED` | humanAction.kind=abort | 标记为放弃，不再写入 |

### 3.2 状态转移合法表

只有以下转移合法，其它一律拒绝：

| from | 允许 to |
|---|---|
| `PLANNED` | `BEATS_READY` |
| `BEATS_READY` | `DRAFTING_DONE`, `ESCALATED_TO_HUMAN` |
| `DRAFTING_DONE` | `AI_VALIDATED`, `ESCALATED_TO_HUMAN` |
| `AI_VALIDATED` | `AWAITING_HUMAN` |
| `AWAITING_HUMAN` | `HUMAN_DISCUSSING`, `HUMAN_REQUESTED_REVISION`, `CONFIRMED`, `ABORTED` |
| `HUMAN_DISCUSSING` | `AWAITING_HUMAN`, `HUMAN_REQUESTED_REVISION`, `CONFIRMED`, `ABORTED` |
| `HUMAN_REQUESTED_REVISION` | `REVISING` |
| `REVISING` | `AI_VALIDATED`, `ESCALATED_TO_HUMAN` |
| `ESCALATED_TO_HUMAN` | `AWAITING_HUMAN` |
| `CONFIRMED` | `PERSISTED` |
| `PERSISTED` | （终态，但允许通过 `revisit_chapter` 事件回退到 REVISING） |
| `ABORTED` | （终态） |

### 3.3 与 events.jsonl 的对应

| 状态进入 | 追加的事件 kind |
|---|---|
| `BEATS_READY` | `beats_committed`（可选） |
| `DRAFTING_DONE` | `draft_committed`（可选） |
| `AI_VALIDATED` | `gate_decision`（必有） |
| `CONFIRMED` | `chapter_confirmed`（actor.kind=human） |
| `PERSISTED` | `scene_confirmed` × N + `chapter_confirmed`（两阶段 commit） |

详见 `event-replay.md`。

---

## 4. ReviewSession 状态机

为了减少耦合，ReviewSession 自己有一份与 Chapter 平行的状态机（取自 `hitl-protocol.md`，这里再次列出便于实现）：

```
INITIATED ──► IN_PROGRESS ──► (accept) CONFIRMED
                  │
                  ├── (request_revision) REVISION_REQUESTED ──► REVISING
                  │                                                  │
                  └────────────────────────────────────────────────  IN_PROGRESS（回到讨论 / 重审）
                  │
                  └── (abort) ABORTED
```

编排器**必须**保证 ReviewSession.state 与 Chapter.status 在每次 humanAction 后同步更新（写盘前完成）。

---

## 5. 并发与锁

- 单 Project 的 Stage / Chapter 推进是串行的（fcntl 锁，见 `spec/isolation.md` I-04）；
- 同一阶段内的"并行子任务"（如多场景并行 Drafting）由编排器自行调度，但写盘必须串行；
- 跨 Project 编排器可并发（见 `spec/multi-tenant.md`）。
