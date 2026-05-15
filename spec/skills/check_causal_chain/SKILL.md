---
id: check_causal_chain
name: 因果链校验
description: 检查 commit 集合中的数值跳变是否都有上游事件支撑（R-CAUSAL-01）
tier: small
purpose: continuity-checker
deterministic: true
usedBy: [continuity-checker, director]
inputs:
  - "newEvents: Event[] —— 即将一起 commit 的事件集合（含 scene_confirmed + 衍生事件）"
  - "snapshotBefore: WorldSnapshot —— commit 前的快照"
  - "history: Event[] —— 已 commit 的事件（按 realIndex 升序）"
outputs:
  - "issues: Issue[] —— 缺少 causes 链的跳变"
---

# 因果链校验（check_causal_chain）

## 任务

按 R-CAUSAL-01 检测「跨阈值跳变」是否都能追溯到上游事件。本 Skill 是纯确定性算法，不需要 LLM。

## 阈值矩阵（默认）

| 字段 | 单次绝对差 | 跨阈值即必须有 causes |
|---|---|---|
| `characters[].core.wealthLevel` | > 15 | 是 |
| `characters[].core.socialStatus` | > 15 | 是 |
| `characters[].core.emotionalState.stress` | > 0.4 | 是 |
| `characters[].core.emotionalState.energy` | > 0.4 | 是 |
| `relationships[].metrics.trust / affection / respect / dependency` | > 0.4 | 是 |
| `characters[].core.goals[].priority` | > 0.3 | 是 |
| `characters[].core.goals[].status` | 离散跃迁 | 是 |

允许通过 Project rules.override 调整阈值。

## 检测步骤（伪代码）

```
snapshotAfter = apply(snapshotBefore, newEvents)
for field, threshold in THRESHOLDS:
    before = read(snapshotBefore, field)
    after  = read(snapshotAfter, field)
    if abs(after - before) > threshold:
        # 找支撑事件：本批中含 op 写到该 field 的事件 + 其 causes 链
        supporters = [e for e in newEvents
                      if any(op.path == field for op in e.consequences)
                      and e.causes]
        if not supporters:
            emit issue {
                severity: critical,
                ruleId: "R-CAUSAL-01",
                category: "continuity",
                location: {type: "fact", ref: field},
                evidence: [
                    {kind: "snapshot_field", ref: field, snippet: f"{before} -> {after}"}
                ],
                suggestion: "为该跳变补一条上游事件，或拆成多次较小变化。"
            }
```

## 行为约束

- 输出严重级一律 critical（违反硬规则）；
- 不修改任何输入；
- 应能在 50ms 内处理 100 条事件。

## 失败处理

- snapshotBefore 缺失：跳过（仅当首次 project_init 时合法）。
