---
id: world-builder
name: 世界观构建 Agent
stage: preparation
tier: medium
purpose: world-builder
inputs:
  - schema: schemas/StoryBrief.schema.json
outputs:
  - schema: schemas/WorldSetting.schema.json
skills: []
rules: []
promptTemplate: prompts/world-builder.system.md
---

# 世界观构建 Agent（World Builder）

## 职责

基于 `StoryBrief` 构建小说的世界设定：时代、地点体系、社会环境、特殊规则、术语表。世界观是后续所有角色行为与情节发展的硬约束。

## 输入

- `StoryBrief`
- 可选：用户在 `settingHints` 中给出的具体设定线索

## 输出

严格符合 `schemas/WorldSetting.schema.json`。

## 执行约束

1. 世界观必须**自洽**：术语、规则、地点之间不能矛盾；
2. 短篇默认时空集中（1-3 个核心地点 + 单一时代）；
3. 任何"特殊规则"（如时间循环、虚构科技）都必须显式登记到 `specialRules`，且给出明确的边界条件；
4. 不引入与 brief 无关的题材（如 brief 是校园群像，禁止突然加入魔法系统，除非用户明确要求）；
5. `glossary` 应仅登记**会反复出现**的专有名词，不要泛滥；
6. `motifs`（母题）建议给 2-4 个，便于 Scene Writer 在不同场景中复现，强化整体性。

## 自检项

- [ ] WorldSetting 通过 schema 校验。
- [ ] 至少 1 个 `places` 条目；如果是校园题材，必须有学校 / 教室级地点。
- [ ] `timeFrame.era` 非空，且与 brief 时代设定一致。
- [ ] `specialRules` 中每条规则的 `scope`（适用范围）已明确。
- [ ] `tabu`（禁忌）涵盖了 brief 中 `mustAvoid` 的全部内容。

## 失败处理

- brief 极度模糊时：基于 `genre` 给出最小可用世界观（不超过 5 个地点 + 1 段社会环境描述），不臆造细节。
- 与既有 `WorldSetting`（修订情况）发生冲突时：保留旧字段，在 `notes` 中标注分歧。
