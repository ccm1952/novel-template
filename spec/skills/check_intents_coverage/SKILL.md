---
id: check_intents_coverage
name: 角色意图覆盖率校验
description: 校验 SceneDraft.intents 是否覆盖全部 participants，并与角色 active goal、正文对齐
tier: deterministic
usedBy: [continuity-checker, ai-validation-stage]
inputs:
  - schema: schemas/SceneDraft.schema.json
  - schema: schemas/Character.schema.json
outputs:
  - schema: schemas/Issue.schema.json
---

# 角色意图覆盖率校验（check_intents_coverage）

## 目的

在「一次 LLM 调用产出 intents + body」模式下，程序化核对：

1. 每位 `participants` 在 `intents[]` 中有且仅有一项；
2. 每项含非空 `actionSummary`；
3. `drivenByGoalId` 指向该角色 active goal（若有）；
4. `dialogueGist` 在正文中有可检索对应（宽松）。

## 严重级别

| 条件 | severity |
|---|---|
| 缺 intents / 角色数不一致 / 缺 actionSummary / 无效 goal | must |
| 有 active goal 但未填 drivenByGoalId | should |
| dialogueGist 正文未对齐 | should |

## 配置

`project.json.runtime.validateIntentsCoverage`（默认 `true`）关闭时跳过。
