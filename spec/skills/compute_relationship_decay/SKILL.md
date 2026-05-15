---
id: compute_relationship_decay
name: 关系衰减计算
description: 检测长期无互动的关系是否发生预期衰减（S-RELATIONSHIP-DECAY-01）
tier: small
purpose: longform-continuity-auditor
deterministic: true
usedBy: [longform-continuity-auditor]
inputs:
  - "relationships: Relationship[] —— 所有关系档案"
  - "events: Event[] —— 全篇 events.jsonl"
  - "chapters: Chapter[] —— 按 index 升序"
  - "snapshotsByChapter: { [chapterId]: WorldSnapshot }"
  - "lengthCategory: flash | short | novella | novel"
outputs:
  - "issues: Issue[]"
  - "report: { perRelationship: { relationshipId, lastInteractChapter, gapChapters, expectedDecay, actualDelta }[] }"
---

# 关系衰减计算（compute_relationship_decay）

## 任务

按 S-RELATIONSHIP-DECAY-01 检测「长间隔无互动」的关系是否符合自然衰减节奏。

## 检测步骤

```
仅当 lengthCategory ∈ {novella, novel} 时启用。

for rel in relationships:
    if rel.metadata.frozen == true: continue
    if either side character status ∈ {dead, missing}: continue

    # 找最近一次互动章
    last = find_last_chapter_with_interaction(rel, events, chapters)
    gap = (current_chapter.index - last.index) if last else len(chapters)

    if gap >= 5:
        expected_decay = {
            intimacy:   gap * 0.02,
            dependency: gap * 0.02,
            trust:      gap * 0.01,
            affection:  gap * 0.01,
        }
        actual_delta = snapshot_at(current).metrics - snapshot_at(last).metrics
        for metric, expected in expected_decay:
            if actual_delta[metric] == 0 or abs(actual_delta[metric]) < expected * 0.5:
                emit should issue with metric / expected / actual
```

## 互动定义

`Relationship` 双方都出现在以下任一事件中视为互动：
- `scene_confirmed` 且双方都在 participantIds；
- `offscreen_event` 且 consequences 涉及该关系；
- `relationship_label_change` 且 target 是该关系；
- 任何 consequences 含 `relationships/<rel.id>/...` 的事件。

## 行为约束

- 严重级 should（默认）；nice 当差距很小；
- 不修改 relationships；
- evidence 必须给出 last interaction chapter + gap + 期望衰减值。

## 失败处理

- events 为空 或 chapters 不足 5 章：返回空 issues + info「样本不足」。
