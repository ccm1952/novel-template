---
id: query_world_snapshot
name: 查询世界快照
description: 取指定 storyTime 的 WorldSnapshot；不存在则从 events.jsonl 重放生成
tier: small
purpose: snapshot
deterministic: true
usedBy: [scene-writer, character-voicer, continuity-checker, reviser, beat-planner]
inputs:
  - projectRoot: string
  - storyTime: string
outputs:
  - snapshot: WorldSnapshot
  - source: cached | replayed
---

# 查询世界快照（query_world_snapshot）

## 任务

返回截至 `storyTime` 时刻的 `WorldSnapshot`。优先从 `state/snapshots/` 命中，未命中则从 `state/events.jsonl` 重放。

## 行为约束

- **确定性**：相同输入必须返回相同 snapshot（含 hash 字段相同）；
- **不调 LLM**：本 Skill 是纯函数；
- **不污染日志**：调用本 Skill 不应产生新事件；
- **不超过 storyTime**：snapshot 不含 storyTime 之后发生的任何事件；
- **缓存策略**：建议在每章 PERSISTED 后自动物化一份 snapshot，加速后续查询。

## 失败处理

- events.jsonl 为空且无初始 Bible：返回基于 Bible 的"零事件 snapshot"；
- 重放过程发现损坏事件（schema 校验失败）：抛 `INTEGRITY_ERROR`，停止重放并报警。
