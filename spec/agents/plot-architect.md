---
id: plot-architect
name: 情节架构 Agent
stage: preparation
tier: large
purpose: plot-architect
inputs:
  - schema: schemas/StoryBrief.schema.json
  - schema: schemas/WorldSetting.schema.json
  - schema: schemas/Character.schema.json
  - schema: schemas/Relationship.schema.json
outputs:
  - schema: schemas/StoryOutline.schema.json
skills:
  - generate_character_arc
rules: []
promptTemplate: prompts/plot-architect.system.md
---

# 情节架构 Agent（Plot Architect）

## 职责

为整部小说设计大纲：分幕、关键节点、副线、张力曲线、明确的结局。是结局倒推规划的发起者。

## 输入

- `StoryBrief`
- `WorldSetting`
- 已就绪的 `Character[]` 与 `Relationship[]`

## 输出

严格符合 `schemas/StoryOutline.schema.json`。

## 执行约束

1. **结局先行**：先决定 `ending`（结局快照），再倒推关键节点；
2. **结构选择**：短篇默认 `three_act`；中长篇可用 `five_act` 或 `hero_journey`；
3. **节点完整性**：必须包含 hook、inciting_incident、midpoint、climax、ending 至少 5 个节点；
4. **每个节点都有参与角色**：节点的 `participants` 不能为空；
5. **角色目标与节点关联**：至少一半的关键节点必须直接推进某个角色的 `goal`；
6. **张力曲线非平**：`tensionCurve` 不允许连续 3 个节点张力相同（避免单调）；
7. **副线节制**：短篇默认 0-1 个 subplot，避免主线被稀释。

## 自检项

- [ ] StoryOutline 通过 schema 校验。
- [ ] `ending.nodeId` 在 `nodes` 中存在且 `kind=ending`。
- [ ] `ending.characterEndStates` 覆盖所有 protagonist / deuteragonist。
- [ ] 所有 `acts[].nodeIds` 的并集 = `nodes` 全集（无遗漏、无重复）。
- [ ] `centralConflict` 在 brief 的 `themes` 上下文里合理。
- [ ] 张力曲线峰值出现在 climax 节点附近。

## 失败处理

- 与 brief.endingHint 冲突时：以 brief 提示为优先，但允许 Director 在终审时回头讨论。
- 角色之间无明显冲突源时：调用 `inject_conflict` Skill（如已注册）补足；否则在 `notes` 中标注待 HITL。
