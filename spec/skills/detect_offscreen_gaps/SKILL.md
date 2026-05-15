---
id: detect_offscreen_gaps
name: 幕后事件缺口检测
description: 检测跨章 WorldSnapshot diff 与事件链是否能完整解释（R-OFFSCREEN-EVENTS-01）
tier: small
purpose: longform-continuity-auditor
deterministic: true
usedBy: [longform-continuity-auditor, continuity-checker]
inputs:
  - "snapshotsByChapter: { [chapterId]: WorldSnapshot } —— 每章结束时的快照"
  - "events: Event[] —— 全篇 events.jsonl"
  - "chapters: Chapter[] —— 按 index 升序"
outputs:
  - "issues: Issue[]"
  - "report: { gaps: { fromChapter, toChapter, field, before, after, supportingEvents: string[] }[] }"
---

# 幕后事件缺口检测（detect_offscreen_gaps）

## 任务

按 R-OFFSCREEN-EVENTS-01 检测「两章之间出现显著状态变化但无事件支撑」的情况。本 Skill 是纯确定性算法。

## 阈值矩阵（默认）

| 字段 | 跨章 Δ 阈值 |
|---|---|
| `characters[].core.wealthLevel` | > 10 |
| `characters[].core.socialStatus` | > 10 |
| `characters[].core.occupation` | 任意变化 |
| `characters[].core.status` | 任意变化 |
| `relationships[].metrics.{trust, affection, dependency, respect}` | > 0.3 |
| `characters[].core.location`（隐含字段） | 跨城 / 跨地区 |
| `characters[].knownFacts` 新增 | 任意新增（除来源于上一章 scene_confirmed） |
| `characters[].goals[].status` | 离散跃迁 |

## 检测步骤（伪代码）

```
for i in 1..len(chapters)-1:
    chN = chapters[i-1], chNext = chapters[i]
    snapBefore = snapshotsByChapter[chN.id]
    snapAfter  = snapshotsByChapter[chNext.id]
    delta = diff(snapBefore, snapAfter, THRESHOLDS)
    for field_change in delta:
        # 找两章之间的支撑事件
        between = events.filter(e =>
            e.kind in {offscreen_event, time_skip, location_travel,
                       character_exit, character_introduced, knowledge_acquired,
                       wealth_level_change, social_status_change, world_state_change}
            and chN.storyTimeEnd ≤ e.storyTime ≤ chNext.storyTimeStart
            and any(op.path == field_change.path for op in e.consequences)
        )
        if not between and not chNext.notes contains "acceptableImplicitDelta=true":
            emit critical issue R-OFFSCREEN-EVENTS-01 with field_change + missing supporting event
```

## 行为约束

- 严重级一律 critical（违反硬规则）；
- evidence 必须包含 field path + before / after + 两章之间已有事件列表（如果有但不足）；
- 不修改输入；
- 对 100 章 + 5000 事件应在 1s 内完成。

## 失败处理

- snapshotsByChapter 缺失某章：返回 1 条 info issue「缺少章节快照，跳过该相邻对」；
- chapters 不足 2 章：直接返回空 issues。
