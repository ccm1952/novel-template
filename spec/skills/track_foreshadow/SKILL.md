---
id: track_foreshadow
name: 伏笔追踪与回收度 + 节奏评估
description: 跟踪 foreshadow_opened / foreshadow_closed 与文本中显性强调的细节，对应 S-CHEKHOV-01 + S-FORESHADOW-CADENCE-01
tier: small
purpose: continuity-checker
deterministic: false
usedBy: [continuity-checker, director, longform-continuity-auditor]
inputs:
  - "text?: string —— 待校验文本（场景或终稿）"
  - "events: Event[] —— 截至当前的所有事件"
  - "snapshot: WorldSnapshot"
  - "outline?: StoryOutline —— 含 acceptableOpenHooks"
  - "chapters?: Chapter[] —— 长篇专用，含 index"
  - "lengthCategory: flash | short | novella | novel"
outputs:
  - "report: { openHooks: OpenHook[], emphasizedDetails: EmphasizedDetail[], cadence: { perWindow: { startCh, endCh, openedCount, closedCount, delta }[] } }"
  - "issues: Issue[]"
---

# 伏笔追踪与回收度 + 节奏评估（track_foreshadow）

## 任务

围绕 **S-CHEKHOV-01**（是否回收） + **S-FORESHADOW-CADENCE-01**（节奏均衡）提供四项能力：

1. **统计未关闭伏笔**：扫描 events.jsonl 中所有 foreshadow_opened 但未配对 foreshadow_closed 的伏笔（reading from `snapshot.world.openHooks`）；
2. **检测无效强调**：文本中重复出现 ≥ 2 次的具体物件 / 动作 / 名字，但没有对应的 foreshadow_opened 事件；
3. **终审检查**：当 stage = qa 时，按 lengthCategory 校验未关闭伏笔数量是否达标，对照 `outline.acceptableOpenHooks` 白名单；
4. **节奏窗口扫描**（S-FORESHADOW-CADENCE-01，长篇专用）：以 5 章为滑动窗口统计 `opened - closed`，超阈值时发 issue。

## 阈值

| lengthCategory | 跨章未关闭上限 | 终审 openHooks 上限 |
|---|---|---|
| flash | n/a | 0 |
| short | n/a | 0 |
| novella | 6 章 should / 10 章 must | ≤ 1（需显式 acceptable） |
| novel | 8 章 should / 12 章 must | ≤ 1（需显式 acceptable） |

## 检测流程

```
1. 从 snapshot.world.openHooks + events 中重建所有伏笔：
   { id, openedAt, closedAt?, summary, expectedClosureBy? }
2. 对未 closed 的伏笔：
   - 若 expectedClosureBy < currentStoryTime: severity = must；
   - 若跨章数超过阈值：severity = should / must；
   - 终审阶段任何未 closed 且不在 outline.acceptableOpenHooks 中：critical。
3. 对文本中重复 ≥ 2 次的细节：
   - 若无对应 foreshadow_opened，则发 nice issue（建议显式登记）。

# S-FORESHADOW-CADENCE-01 节奏窗口（仅 lengthCategory ∈ {novella, novel}）
4. 滑动 5 章窗口：
   for window in sliding(chapters, size=5):
       opened = events_in_window.count(kind=foreshadow_opened)
       closed = events_in_window.count(kind=foreshadow_closed)
       delta = opened - closed
       if delta > +3: emit should issue "开伏笔过多堆积，窗口 [start..end] delta=+N"
       if delta < -3: emit should issue "突击回收，窗口 [start..end] delta=-N"
5. 全篇进度 70% 点之后：
   late_opens = events.filter(kind=foreshadow_opened and chapter.index > 0.7 * len(chapters))
   for fo in late_opens:
       if fo.id not in outline.acceptableOpenHooks:
           emit must issue "结尾段仍在开新伏笔"
```

## 行为约束

- 不修改 events / snapshot；
- evidence 必须包含开伏笔事件 id + 期望关闭点（若有）；
- suggestion 中给出最小修复路径（添加 foreshadow_closed / 改 outline.notes / 删除强调）。

## 失败处理

- 无 events / 无 snapshot：跳过并返回 1 条 info issue。
