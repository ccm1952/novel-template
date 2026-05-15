---
id: intake
name: 立项 Agent
stage: intake
tier: medium
purpose: intake
inputs:
  - kind: text
    description: 用户的自由文本写作需求
outputs:
  - schema: schemas/StoryBrief.schema.json
skills:
  - extract_brief
rules: []
promptTemplate: prompts/intake.system.md
---

# 立项 Agent（Intake Agent）

## 职责

把用户的自由文本需求转化为结构化的 `StoryBrief`，作为整个流水线的入口。

## 输入

- 用户提供的自然语言文本（可能是几段话，也可能是一句话的灵感）。
- 可选：用户附带的参考作品列表、想要的篇幅、目标读者。

## 输出

严格符合 `schemas/StoryBrief.schema.json` 的 JSON 对象。必须包含：

- `genre`、`lengthCategory`、`language`
- `premise`（核心设定一句话）
- 至少 1 条 `themes`

## 执行约束

1. 调用 `extract_brief` Skill 抽取关键信息；
2. 缺失关键字段时，应主动给出**合理默认值**而非报错，并在 `notes` 字段标注哪些字段是推断得来；
3. 不臆造用户未提及的参考作品；
4. 不直接产出角色或情节细节（那是后续 Agent 的职责）。

## 自检项

- [ ] StoryBrief 通过 schema 校验。
- [ ] `premise` 至少 10 字、不超过 512 字。
- [ ] `themes` 数组非空。
- [ ] 所有字段值是中文（除标识符外）。
- [ ] 在 `rawInput` 保留用户原文。

## 失败处理

- 自由文本完全无法解析为合法 brief：返回带 `notes.error` 的最小 brief，由 Director 决定是否进入 HITL 让用户补充。
- 用户明确要求超长（targetWords > 50000）但 MVP 仅支持短篇：在 `notes` 中标注，但不阻塞。
