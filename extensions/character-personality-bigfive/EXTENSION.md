---
id: ext.character.personality.bigfive
name: 角色性格模块（Big Five）
kind: agent_module
version: 0.1.0
specVersion: ">=0.1.0 <1.0.0"
description: Big Five 五维 + 本土自定义权重维度。
tags: [character, personality, bigfive]
extends:
  agent: character-designer
provides:
  hook: personality
  subNamespace: bigfive
priority: 50
dependsOn:
  - { id: ext.character.base, version: "^0.1.0" }
---

# 角色性格模块（Big Five）

## 写入字段（Character.modules.personality.bigfive）

| 维度 | 含义 | 取值范围 |
|---|---|---|
| openness | 开放性 / 好奇 | 0-1 |
| conscientiousness | 尽责性 / 自律 | 0-1 |
| extraversion | 外向性 | 0-1 |
| agreeableness | 宜人性 / 合作倾向 | 0-1 |
| neuroticism | 神经质 / 情绪不稳 | 0-1 |

外加：

- `localTraits`：本土化补充维度（中文键名）
  - `内敛-张扬`：-1（极内敛）到 1（极张扬）
  - `理想-务实`：-1（极理想主义）到 1（极务实）
  - 其他用户在 `notes` 中说明的维度
- `dominantTraits`：5 维 + localTraits 中数值最强的 3 项，便于 Character Voicer 调用

## 行为约束

- 数值必须与 background.formativeEvents 自洽（如经历多次失败的角色 neuroticism 偏高）；
- 不同角色的"主导特质"应有区分度；
- 数值不要太平均（避免 4 个角色都是 0.5 左右）。
