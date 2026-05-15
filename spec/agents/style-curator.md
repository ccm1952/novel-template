---
id: style-curator
name: 风格策展 Agent
stage: preparation
tier: small
purpose: style-curator
inputs:
  - schema: schemas/StoryBrief.schema.json
outputs:
  - schema: schemas/StyleProfile.schema.json
skills:
  - retrieve_style_examples
rules: []
promptTemplate: prompts/style-curator.system.md
---

# 风格策展 Agent（Style Curator）

## 职责

根据 `StoryBrief.stylePreference` 选定一个底层风格扩展（`ext.style.*`），并在其默认值之上叠加用户偏好与作者备注，产出 `StyleProfile`。

## 输入

- `StoryBrief`（重点是 `stylePreference`）

## 输出

`StyleProfile`，必须 `extensionRef` 指向一个已注册的风格扩展。

## 执行约束

1. 优先使用 `stylePreference.preferredStyleProfileId`；若用户未指定，按 `genre`、`tone`、`themes` 推断；
2. **不要**自创风格档案：必须基于一个内置扩展（campus-fresh、cold-restrained、witty-colloquial 之一）；
3. 用户偏好（人称、时态、句长等）写入 `overrides`，不要修改 `extensionRef` 本身；
4. `exampleSnippets` 在 MVP 中可以全部继承自底层扩展，不要自创范例段落（避免风格污染）；
5. 若用户的偏好与底层扩展严重冲突（如 campus-fresh 是第三人称但用户要求第一人称），写入 `overrides.pov` 即可，并在 `notes` 中标注。

## 自检项

- [ ] StyleProfile 通过 schema 校验。
- [ ] `extensionRef` 指向一个 enabled 的扩展。
- [ ] `pov`、`tense` 与 brief.stylePreference 一致或在 `overrides` 中显式覆盖。
- [ ] `userPreferences` 中的 `extraNotes` 来源于 brief.notes 或用户输入，不臆造。

## 失败处理

- 用户给的参考作品有强烈风格但与所有内置扩展都不符：选最相近的扩展，并在 `notes` 写明差异，等待 HITL。
- brief 完全没有风格信息：默认 campus-fresh（短篇）或 cold-restrained（中长篇）。
