# 持久化、事件源与重放

本文规定单个 Project 内所有状态的持久化方式、事件源机制、世界状态重放、章节落盘流程，以及版本迁移策略。

---

## 一、设计思路

- **事件源**：所有"被 CONFIRMED 的故事进展"以不可变事件形式追加到 `state/events.jsonl`，这是该 Project 的真理之源。
- **物化视图**：任意 storyTime 的 `WorldSnapshot` 由事件日志重放得出。`state/current.json` 与 `state/snapshots/*` 都是物化视图，可被随时重建。
- **工作区 vs 权威区**：
  - **工作区**（drafts、未 CONFIRMED 的章节）允许频繁覆盖；
  - **权威区**（events.jsonl、manuscript/）一旦写入即不可变（除非显式回滚）。

---

## 二、文件持久化策略

| 数据类型 | 文件 | 写入策略 |
|---|---|---|
| Project 元信息 | `project.json` | 单文件，put 时原子重写 |
| Story Bible | `bible/*.json`、`bible/characters/<id>.json` | 单文件，原子重写；修改前自动备份至 `bible/.history/` |
| Chapter 列表 | `chapters/chapters.json` | 单文件，原子重写 |
| Beat 列表 | `beats/<chapterId>.json` | 单文件，原子重写 |
| 草稿正文 | `drafts/<chapterId>/scene-XX.draft.md` | 单文件，可多版本（保留 `revisions/v1`、`v2`） |
| 草稿元数据 | `drafts/<chapterId>/ai-validation.json`、`review-session.json` | 单文件，按需更新 |
| 权威成稿 | `manuscript/<chapterId>.md` | 单文件，仅在 CONFIRMED 时写入；已写入后只能"回滚" |
| 事件日志 | `state/events.jsonl` | AppendLog，只追加 |
| 当前世界快照 | `state/current.json` | 单文件，每次新事件后重写 |
| 历史快照 | `state/snapshots/<storyTime>.json` | 单文件，按需创建 |
| 终审报告 | `qa/*.json`、`qa/final-report.md` | 单文件，每次终审后重写 |
| 交付资产 | `delivery/*.md` | 单文件，每次交付后重写 |

### 原子写入

所有"单文件"写入应实现为：

1. 写入临时文件 `<target>.tmp.<pid>.<timestamp>`；
2. `fsync`；
3. `rename` 到目标路径。

避免出现读到半截写入的文件。

---

## 三、Story Bible 的可变性

`bible/` 下的文件在 Stage 1 完成后**默认不可改**。如果在 Drafting 或 HITL 阶段确实需要修改 Story Bible（例如人物补充设定、关系调整、大纲微调），必须：

1. 把原文件备份到 `bible/.history/<timestamp>/<filename>`；
2. 写入新版本；
3. 在 `state/events.jsonl` 追加一条 `kind: "bible_revision"` 事件，记录修改前后的差异。

这保证整部小说的演化历史可被完整回放。

---

## 四、事件源（events.jsonl）

### 事件类型

事件统一遵循 `schemas/Event.schema.json` 定义。常见 `kind`：

| kind | 触发时机 | 内容 |
|---|---|---|
| `scene_confirmed` | 一个场景被 HITL 接受 | 场景摘要、参与角色、地点、storyTime、StateDelta |
| `chapter_confirmed` | 整章被 HITL 接受 | 包含 chapterId、各场景列表 |
| `bible_revision` | Story Bible 被修订 | 修改的字段、原值、新值 |
| `chapter_rollback` | 章节被回滚 | 被回滚的 chapterId、回滚原因 |
| `project_milestone` | 项目级里程碑 | 比如完成 Stage 1、完成全部章节、通过 QA |

每条事件必须包含：

```jsonc
{
  "id": "evt-uuid",
  "kind": "scene_confirmed",
  "createdAt": "2026-05-14T10:00:00Z",
  "storyTime": "故事内时间字符串",
  "realIndex": 42,
  "causes": ["evt-xxx", "evt-yyy"],
  "consequences": [
    { "op": "set", "path": "characters/ch-001/modules/personality.bigfive.openness", "value": 0.78 },
    { "op": "add", "path": "events", "value": "..." }
  ],
  "summary": "客观摘要"
}
```

### 追加规则

- 同一 logName 的 append 严格串行（详见 [`storage-contract.md`](storage-contract.md)）；
- 每条事件追加成功后，必须在同一事务中更新 `state/current.json`（重新计算或增量应用 `consequences`）；
- 若 `current.json` 更新失败，必须把刚追加的事件标记为 `pendingApply: true` 或回滚 append（视调用方实现选择，但必须保证最终一致）。

---

## 五、WorldSnapshot 重放

`WorldSnapshot` 可由事件日志重放得出。算法：

```
function buildSnapshot(events, atStoryTime):
  state = emptyState()
  for evt in events:
    if evt.storyTime > atStoryTime: break
    state = applyConsequences(state, evt.consequences)
  return state
```

- 重放结果必须确定性：给定相同事件序列，得到相同的 snapshot；
- 重放使用的"初始状态"来自 `bible/`（人物初始档案、初始关系、初始世界）；
- 重放过程中不调用 LLM；
- 重放性能不在 MVP 关注范围，可全量重算。

### 物化快照（snapshots/）

为了性能，运行时可在重要节点物化 snapshot：

- 每完成一章后；
- 每完成一个 Outline 关键节点后；
- 用户显式调用 `materializeSnapshot(storyTime)`。

`current.json` 始终对应"最新事件之后"的状态。

### 自检：重建一致性

CI / 调用方测试可执行以下自检：

1. 备份 `state/current.json`；
2. 删除 `current.json` 与所有 `snapshots/`；
3. 从 `events.jsonl` 重新重放，生成新的 `current.json`；
4. 对比新旧 `current.json`，必须完全一致。

任何不一致都说明事件源不完整或 `applyConsequences` 非确定性，必须修复。

---

## 六、章节落盘流程（两阶段提交）

当一个章节进入 `CONFIRMED` 状态时，执行如下流程：

1. **预校验**
   - Review Session 状态为 CONFIRMED；
   - AI 校验已通过；
   - 所有场景的 SceneDraft 都存在。
2. **写入 manuscript**
   - 拼合该章节所有 SceneDraft 为 `manuscript/<chapterId>.md`；
   - 原子写入（临时文件 + rename）。
3. **抽取事件**
   - 调用 `summarize_event` Skill，从章节内容抽取 `Event` 对象；
   - 校验 Event 通过 `Event.schema.json`。
4. **追加 events.jsonl**
   - 串行 append 一条 `chapter_confirmed` 事件 + 每个场景对应的 `scene_confirmed` 事件。
5. **更新 current.json**
   - 根据 consequences 增量应用到 `state/current.json`；
   - 原子写入。
6. **更新 chapter.status**
   - 把 chapter.status 改为 `PERSISTED`，写回 `chapters/chapters.json`。
7. **失败回滚**
   - 任意步骤失败：
     - 步骤 2 失败：删除临时文件；不做后续。
     - 步骤 3-5 失败：删除已写入的 `manuscript/<chapterId>.md`；events.jsonl 不追加。
     - 步骤 6 失败：保留前几步结果，但章节状态保持 `CONFIRMED`（未 PERSISTED），下一次再尝试落盘。

---

## 七、章节回滚

已 PERSISTED 的章节可以被"回滚"以重写。回滚必须显式触发，流程：

1. 在 `events.jsonl` 追加一条 `chapter_rollback` 事件，标注回滚的 chapterId 与原因；
2. 将该章节的 `status` 改为 `AWAITING_HUMAN`（或 `PLANNED`，由调用方决定）；
3. 将 `manuscript/<chapterId>.md` 移到 `manuscript/.archive/<timestamp>/<chapterId>.md`；
4. 删除该 chapter 后续章节的 `scene_confirmed` / `chapter_confirmed` 事件**不被允许**；如果回滚的不是最后一章，必须级联回滚后面所有章节。

### 级联回滚

- 找到所有 storyTime 晚于被回滚章节的 `scene_confirmed` 与 `chapter_confirmed` 事件；
- 它们的对应章节都进入 `AWAITING_HUMAN`；
- 它们的 manuscript 文件全部归档；
- 在 events.jsonl 追加 `chapter_rollback` 时附 `cascadedChapterIds` 字段说明级联范围。

---

## 八、版本迁移

当 Project 的 `specVersion` 与运行时使用的 spec 版本不一致时：

1. 运行时检查 `spec/migrations/`（本目录在 B2 阶段引入）中是否存在 `<from>-to-<to>.md` 的迁移指南；
2. 若有，则按指南脚本化升级 Project 数据（升级版本会读 events.jsonl、bible/、chapters/ 等并产出新版本结构）；
3. 升级前必须备份整个 Project 目录至 `<projectRoot>/.migration-backup/<timestamp>/`；
4. 升级成功后更新 `project.json.specVersion`；
5. 升级失败则回滚到备份。

0.x 阶段我们尽量避免破坏性变更；若必须发生，会同步提供迁移脚本。

---

## 九、备份建议

- 每部小说本身是 git 仓库，建议常规 `git commit` 来获得历史。
- 对 `events.jsonl` 这种 append-only 文件，`git diff` 友好。
- 对 `manuscript/*.md` 这种章节文件，`git diff` 也友好。
- 对 `state/current.json` 这种频繁重写的物化视图，建议 git 追踪以便回滚，但不要在 commit message 中强调它。
- 不要 commit `trace/`（已默认关闭）、`.lock`（运行时文件）。

---

## 十、可读性优先

为了便于人工调试与审阅，所有 JSON 文件应：

- 缩进 2 空格；
- 字段顺序按 schema 中的字段顺序排列；
- 数组项按合理顺序（如 storyTime 升序、ID 字典序）；
- 不省略可选字段的 null 值（保留为 `null` 而不是缺省），方便人工检查。

虽然这不是机器要求，但极大降低协作成本。
