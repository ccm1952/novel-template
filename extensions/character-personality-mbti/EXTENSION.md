---
id: ext.character.personality.mbti
name: 角色性格模块（MBTI）
kind: agent_module
version: 0.1.0
specVersion: ">=0.1.0 <1.0.0"
description: MBTI 16 型与认知功能。与 bigfive 并存。
tags: [character, personality, mbti]
extends:
  agent: character-designer
provides:
  hook: personality
  subNamespace: mbti
priority: 50
dependsOn:
  - { id: ext.character.base, version: "^0.1.0" }
---

# 角色性格模块（MBTI）

## 写入字段（Character.modules.personality.mbti）

- `type`：四字母 MBTI 类型（INFP / ENTJ / …）
- `cognitiveFunctions`：4 个主导认知功能堆栈（dominant / auxiliary / tertiary / inferior）
- `tendencies`：基于类型的常见行为倾向标签（中文）
- `notes`：选择此类型的简短说明

## 行为约束

- 与同一角色 bigfive 数值大体一致（如 INFP 通常对应 高 neuroticism + 高 openness + 偏内向）；
- 类型选择必须能在 background 中找到支撑；
- 不同角色 MBTI 应有区分度（避免一组角色都是 INTJ）。
