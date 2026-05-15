---
id: ext.character.speech-habits
name: 角色语言习惯模块
kind: agent_module
version: 0.1.0
specVersion: ">=0.1.0 <1.0.0"
description: 用词层级、口头禅、修辞偏好、对白长度倾向。
tags: [character, speech]
extends:
  agent: character-designer
provides:
  hook: speech
priority: 50
dependsOn:
  - { id: ext.character.base, version: "^0.1.0" }
---

# 角色语言习惯模块

## 写入字段（Character.modules.speech）

- `registerLevel`：低 / 中性 / 高 / 学术（影响所选用词）
- `dialect`：方言或地域口音（可空）
- `catchphrases`：1-3 个口头禅
- `preferredWords` / `avoidWords`：词汇偏好与禁用（与 StyleProfile 不同：是角色个人的）
- `rhetoric`：偏好的修辞（如"短句反问"、"自嘲"、"比喻多"）
- `dialogueLength`：短 / 中 / 长（描述偏好）

## 约束

- 与 personality 一致：内向 + 高 neuroticism 多用短句、自嘲；
- 与 age.stage 一致：teen 可有网络流行语，elder 不宜；
- 与 occupation / education 一致：高学历者 registerLevel 偏高；
- 不同角色的 catchphrases 必须互相不重复；
- 不同角色至少要在 catchphrases / rhetoric / dialogueLength 中有一项明显区分。
