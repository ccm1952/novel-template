---
id: compute_arc_progress
name: 角色弧推进度计算
description: 评估每位主要角色每 N 章是否有显著推进（S-CHAPTER-ARC-PROGRESS-01）
tier: small
purpose: longform-continuity-auditor
deterministic: true
usedBy: [longform-continuity-auditor]
inputs:
  - "characters: Character[]"
  - "events: Event[] —— 全篇 events.jsonl"
  - "chapters: Chapter[] —— 按 index 升序"
  - "snapshotsByChapter: { [chapterId]: WorldSnapshot }"
outputs:
  - "issues: Issue[]"
  - "report: { perCharacter: { characterId, role, progressChapters: number[], longestStagnation: number }[] }"
---

# 角色弧推进度计算（compute_arc_progress）

## 任务

按 S-CHAPTER-ARC-PROGRESS-01 评估每位主要角色（protagonist / deuteragonist / antagonist / foil）的推进节奏。

## 阈值

| roleInStory | N（每 N 章至少 1 次推进）|
|---|---|
| protagonist | 3 |
| deuteragonist | 4 |
| antagonist | 5 |
| foil | 5 |

## 显著推进定义（任一即可）

某章被视为「该角色发生推进」当且仅当下述任一成立：

1. snapshot diff（前后章）：emotionalState.stress / energy Δ > 0.3；
2. snapshot diff：wealthLevel / socialStatus Δ > 8；
3. 该角色 goals.status 跨章跃迁（active ↔ achieved / abandoned / transformed）；
4. 该角色作为 target 出现在以下事件中：character_introduced / character_exit / knowledge_acquired / secret_revealed / wealth_level_change / social_status_change / goal_status_change；
5. 该角色至少一个 Relationship.metrics 跨章变化 > 0.2；
6. 该角色 Character.modules.arc.threeStage 在该章有 milestone 完成事件（通过 events 中 consequences 路径识别）。

## 检测步骤

```
for c in characters where c.core.roleInStory in {protagonist, deuteragonist, antagonist, foil}:
    threshold = N[c.core.roleInStory]
    progress_chapters = []
    for ch in chapters:
        if ch.notes contains "quietChapter=true": continue
        if has_progress(c, ch, events, snapshotsByChapter): progress_chapters.append(ch.index)
    
    # 计算最长停滞段
    extended = [0] + progress_chapters + [len(chapters)+1]
    longest_stagnation = max(b - a - 1 for a, b in pairwise(extended))
    
    if longest_stagnation >= threshold:
        severity = "should" if longest_stagnation < threshold * 2 else "must"
        emit issue with character + role + longest_stagnation + threshold
```

## 行为约束

- 严重级 should / must；
- evidence 包含 character.id / role / 最长停滞区间的章节范围；
- 不修改 inputs。

## 失败处理

- lengthCategory ∉ {novella, novel}：直接返回 info「短篇不启用本规则」。
