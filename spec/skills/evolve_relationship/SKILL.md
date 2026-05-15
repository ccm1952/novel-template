---
id: evolve_relationship
name: 演化角色关系
description: 按事件对 Relationship.metrics 做有向增量更新
tier: small
purpose: voicer
deterministic: true
usedBy: [章节落盘流程, BeatPlanner（预演）]
inputs:
  - "relationship: Relationship"
  - "event: Event"
outputs:
  - "delta: 各维度增量（trust / affection / respect / dependency / rivalry / intimacy 中变化项）"
  - "newLabel: 若关系标签需变更（可选）"
  - "rationale: 中文解释"
---

# 演化角色关系（evolve_relationship）

## 任务

把 Event 转化为某条 Relationship 上的多维度数值变化，并可建议关系标签的变更。

## 规则示例（可被扩展替换）

| 事件性质 | trust | affection | respect | dependency |
|---|---|---|---|---|
| 共同经历危机且互助 | +0.2 | +0.15 | +0.1 | +0.1 |
| 一方为私利出卖对方 | -0.5 | -0.3 | -0.3 | 0 |
| 长期共处无冲突 | +0.05 | +0.05 | 0 | 0 |
| 公开赞美对方 | +0.05 | +0.1 | +0.05 | 0 |
| 当众羞辱对方 | -0.2 | -0.2 | -0.4 | 0 |
| 求助被拒 | -0.1 | -0.05 | 0 | -0.2 |

## 行为约束

- **有向**：A→B 与 B→A 必须分别计算；
- **不对称**：同一事件对两端的影响可以不同（如背叛者对被背叛者的 trust 不变，但被背叛者对背叛者的 trust 暴跌）；
- **阶段转换**：当 metrics 跨越某个阈值时建议 `newLabel`：
  - trust > 0.7 且 affection > 0.5 → close_friend
  - trust < -0.3 → enemy 或 adversary
- **写历史**：本 Skill 同时产出一条 `Relationship.history[]` 条目，调用方负责落盘。

## 失败处理

- relationship.from / to 在事件 participants 中都不存在：返回空 delta。
