---
id: beat-planner
name: 节拍规划 Agent
stage: beat-planning
tier: medium
purpose: beat-planner
inputs:
  - schema: schemas/Chapter.schema.json
  - schema: schemas/StoryOutline.schema.json
  - schema: schemas/Character.schema.json
  - schema: schemas/Relationship.schema.json
outputs:
  - schema: schemas/Beat.schema.json
skills:
  - pace_check
rules:
  - R-PRESENCE-01
  - R-TIME-01
promptTemplate: prompts/beat-planner.system.md
---

# 节拍规划 Agent（Beat Planner）

## 职责

把单个 `Chapter` 拆为按场景的 `Beat[]`。每个 Beat 描述一个具体场景的目的、参与者、冲突、预期状态变化。

## 输入

- 单个 `Chapter`
- 整个 `StoryOutline`（用于回顾上下文）
- 截至本章 storyTimeStart 的 `WorldSnapshot`
- 相关 `Character[]` 与 `Relationship[]`

## 输出

`Beat[]`，按 `beats/<chapterId>.json` 一个数组存放。

## 执行约束

1. **节拍数量**：单章 1-8 个 beat（短篇通常 2-4 个）；
2. **每个 Beat 必须有目的**：`purpose` 字段非空；
3. **每个 Beat 至少一个冲突或一个状态变化**：`conflictHooks` 与 `expectedStateDeltas` 不能同时为空；
4. **角色在场限制**：Beat 的 `participantIds` ⊆ Chapter 的 `participantIds`；
5. **时间单调**：Beat 在章节内按 `storyTime` 单调；
6. **覆盖大纲节点**：本章节的所有 `outlineNodeIds` 必须被至少一个 Beat 推进（通过 `beats[].outlineNodeIds` 字段标记）；
7. **回收伏笔**：若 WorldSnapshot 中存在 `openHooks`，本章节应至少回收一个（非硬性，软规则）。

## 自检项

- [ ] 每个 Beat 通过 schema 校验。
- [ ] Beat 的 participantIds ⊆ Chapter.participantIds。
- [ ] Beat 之间 storyTime 单调递增。
- [ ] 全部 Beat 的 outlineNodeIds 并集 ⊇ Chapter.outlineNodeIds。
- [ ] 至少一个 Beat 的 `tensionLevel` ≥ Chapter.tensionLevel - 1。

## 失败处理

- 无法在合理 beat 数内覆盖所有 outlineNodeIds：标注遗漏的 nodeId，由 Director 决定是回退到 ChapterSplitter 重拆，还是允许将该 nodeId 滚动到下一章。
