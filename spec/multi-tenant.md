# 多项目并发

本规范支持**多用户、多项目**同时使用同一份模板。本文规定不同 Project 之间的并发模型、资源配额与共享资源管理。

> 隔离性的硬约束放在 [`isolation.md`](isolation.md)。本文主要谈"并发与配额"。

---

## 一、术语

- **Project**：一部小说的全部状态。对应一个独立目录，详见 [`project-layout.md`](project-layout.md)。
- **Tenant**：一个使用者。MVP 不严格区分租户身份，假定调用方按"目录路径 = 租户隔离边界"。

---

## 二、共享资源（只读）

以下资源被所有 Project 共享，只读访问：

- 模板规范本体：`spec/`（含 schemas、文档）。
- 全局扩展：`extensions/`（含内置扩展，与第三方安装的全局扩展）。
- LLM 客户端实现（调用方提供）。
- Validator 引擎（调用方实现）。

任何运行时都**不得通过这些路径进行写入**。

---

## 三、Project 级资源（可写、隔离）

每个 Project 独占以下资源：

- 自己的目录（`my-novels/<id>/` 或调用方指定的路径）。
- 自己的 `project.json`、`bible/`、`chapters/`、`beats/`、`drafts/`、`manuscript/`、`state/`、`qa/`、`delivery/`。
- 该 Project 启用的 `enabledExtensions`（注意：扩展本身是只读全局资源，但启用列表是 Project 私有）。
- 该 Project 的 LLM 调用配额（详见下文）。

---

## 四、并发约束

### 跨 Project 完全并行

不同 Project 之间无任何共享可变状态，运行时可以完全并行调度，不需要任何跨 Project 协调。

### 同 Project 内的串行化

同一 Project 内：

| 操作 | 并发策略 |
|---|---|
| `state/events.jsonl` 追加 | 串行（互斥） |
| 同一 `<id>.json` 文件的 `put` | 针对该 ID 串行 |
| 不同 namespace 的读写 | 并行 |
| 同一章节的 drafting 与 hitl 流程 | 顺序（一个章节先 draft 完才能 hitl） |
| 不同章节的 drafting | 当前 MVP 仍按顺序，未来支持并行 |
| LLM 调用 | 受 `maxConcurrentLlmCalls` 限制（默认 4） |

### MVP 的简化

MVP 阶段不引入跨进程锁：

- 假定一个 Project 同时只有一个运行时进程在操作；
- 运行时启动时应在 `<projectRoot>/state/.lock` 写入进程 ID 与时间戳，关闭时清理；
- 已存在 `.lock` 且未过期时，新进程拒绝启动并报错；
- 不强制实现分布式协作。

---

## 五、Project 级配额（`project.json.runtime`）

| 字段 | 类型 | 默认 | 含义 |
|---|---|---|---|
| `maxConcurrentLlmCalls` | int | 4 | 同时进行的 LLM 调用数 |
| `maxStageRetries` | int | 3 | 单阶段重试上限 |
| `maxRevisionRounds` | int | 3 | 单章节修订循环上限 |
| `maxDiscussionRounds` | int | 10 | HITL 多轮讨论上限 |
| `tokenBudget` | int? | 不限 | 该 Project 总 token 上限（输入+输出） |
| `costBudgetUsd` | number? | 不限 | 该 Project 总成本上限（美元） |
| `strictExtensions` | bool | false | 扩展依赖缺失时是否启动失败 |
| `aiValidationCriticalThreshold` | int | 0 | AI 校验关键问题阈值（必为 0） |
| `aiValidationScoreThreshold` | number | 0.75 | AI 校验通过分阈值 |
| `qaScoreThreshold` | number | 0.8 | 终审通过分阈值 |

`tokenBudget` 或 `costBudgetUsd` 触顶时，运行时应：

1. 立即中止后续 LLM 调用；
2. 写一份 `state/budget-exhausted.json` 记录中断点；
3. 向调用方抛出可恢复错误，提示人工决定是否提高预算或终止。

---

## 六、扩展启用粒度

[`extensions.md`](extensions.md) 已说明：扩展启用只支持 `global`（仓库可见）与 `project`（仅该 Project 可见）两级。

实际启用列表写在 `project.json.enabledExtensions`，运行时按此列表加载。

不支持章节级、阶段级动态启停。如果确实需要"某些章节用不同风格"，请通过 `StyleProfile` 切换或 `Chapter.styleOverride`（B2/B3 时若有需要再引入）。

---

## 七、命名空间冲突防止

多个 Project 同时存在时，可能复用相同的扩展 ID（如 `ext.character.background.standard`）。这没有问题，因为：

- 扩展本体只读，所有 Project 共享同一份；
- Project 各自维护启用列表与 manifest 解析结果，互不影响。

---

## 八、批处理与脚本化

调用方可以编写脚本批量驱动多个 Project（例如同时跑 10 部小说的 QA）：

- 每个 Project 用独立的子进程或独立的运行时实例；
- 共享一个 LLM 客户端实例时，必须自行限流，避免触发厂商速率限制；
- 共享的 LLM 配额建议在 LLM 客户端层加全局限流器，而不在每个 Project 内重复实现。

---

## 九、未来扩展（不在 MVP 范围）

- 真正的多租户身份与权限模型；
- 共享世界 / 共享角色（跨 Project 引用）；
- 中央调度服务（cron + 队列）。

MVP 仅做"独立目录 + 进程级隔离"。
