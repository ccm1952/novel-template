---
id: check_subplot_interleaving
name: 副线交织节奏检测
description: 检测每条副线是否被有节奏地推进（S-SUBPLOT-INTERLEAVING-01）
tier: small
purpose: longform-continuity-auditor
deterministic: true
usedBy: [longform-continuity-auditor]
inputs:
  - "outline: StoryOutline —— 含 subplots[]"
  - "chapters: Chapter[] —— 按 index 升序，含 subplotsTouched"
  - "events: Event[] —— 可选，用于 subplot_started / subplot_resolved 事件追踪"
outputs:
  - "issues: Issue[]"
  - "report: { perSubplot: { subplotId, touchedChapterIndices: number[], maxGap: number, coverage: number, startMismatch: boolean, endMismatch: boolean }[] }"
---

# 副线交织节奏检测（check_subplot_interleaving）

## 任务

按 S-SUBPLOT-INTERLEAVING-01 评估每条副线在全书章节中的推进节奏。

## 阈值矩阵

| priority | should（连续未推进章数） | must（连续未推进章数） |
|---|---|---|
| A | 4 | 7 |
| B | 6 | 10 |
| C | 8 | 14 |

## 检测步骤

```
for sub in outline.subplots:
    touched = [c.index for c in chapters if sub.id in (c.subplotsTouched or [])]
    if touched is empty:
        emit must issue "副线 X 全篇未推进"
        continue

    # 计算最长 gap
    extended = [0] + touched + [len(chapters)+1]
    max_gap = max(b - a - 1 for a, b in pairwise(extended))

    threshold_should, threshold_must = THRESHOLD[sub.priority]
    if max_gap >= threshold_must:
        emit must issue "副线 X 连续 max_gap 章未推进"
    elif max_gap >= threshold_should:
        emit should issue

    # 起止节点对齐
    if sub.expectedChapterSpan:
        if min(touched) < sub.expectedChapterSpan[0]:
            emit should issue "副线 X 在预期起点之前激活"
        if max(touched) > sub.expectedChapterSpan[1]:
            emit must issue "副线 X 超出预期结束范围"

    # 占比检查
    coverage = len(touched) / len(chapters)
    if coverage > 0.7:
        emit should issue "副线 X 喧宾夺主，覆盖率 coverage > 0.7"
```

## 行为约束

- 严重级按上表与额外约束选择；
- evidence 必须包含 subplotId / 触发章节列表 / max_gap；
- 不修改 outline / chapters。

## 失败处理

- outline.subplots 为空：直接返回空 report + info issue「无副线，跳过」；
- chapters 字段无 subplotsTouched：返回 info「无副线追踪数据，本规则降级」。
