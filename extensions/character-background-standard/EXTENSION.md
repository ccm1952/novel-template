---
id: ext.character.background.standard
name: 角色背景模块（标准）
kind: agent_module
version: 0.1.0
specVersion: ">=0.1.0 <1.0.0"
description: 为角色填充家庭、教育、关键经历、形成性关系、经济历史等背景信息。
tags: [character, background]
extends:
  agent: character-designer
provides:
  hook: background
priority: 50
dependsOn:
  - { id: ext.character.base, version: "^0.1.0" }
---

# 角色背景模块（标准）

## 写入字段（Character.modules.background）

- `birthplace`：出生地名（中文）
- `family`：原生家庭结构、父母情况、兄弟姐妹
- `education`：学历 / 学校 / 关键老师 / 学习经历
- `formativeEvents`：童年至青年期的关键事件列表（不超过 5 项）
- `formativeRelations`：影响该角色性格的关键关系（如挚友、初恋、敌人）
- `economicHistory`：家庭经济变迁（用于支撑 wealthLevel 的设定）

## 行为约束

- 不与 Character.core 的 age / occupation / socialStatus 矛盾；
- 不与 WorldSetting.timeFrame.era 矛盾（如当代故事不能写"私塾启蒙"）；
- 不臆造 brief.mustAvoid 中的元素；
- 关键事件应在年龄上可解释（如 18 岁的角色不能"30 岁经历过的某事"）；
- 兄弟姐妹的存在需与其他角色一致（如另一角色已声明独生子女）。
