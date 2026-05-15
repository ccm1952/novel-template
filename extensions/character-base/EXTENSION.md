---
id: ext.character.base
name: 角色基础模块
kind: agent_module
version: 0.1.0
specVersion: ">=0.1.0 <1.0.0"
description: 为每位角色生成 Character.core 必填字段，并初始化核心目标。
tags: [character, base, seed]
extends:
  agent: character-designer
provides:
  hook: seed
priority: 10
---

# 角色基础模块（ext.character.base）

## 定位

是 character-designer 的"种子"模块。**必须启用**，否则后续 character-* 扩展无处可挂。

## 写入字段

仅写 `Character.core` 命名空间下的字段：

- `roleInStory`（protagonist / deuteragonist / antagonist / foil / mentor / supporter / minor / narrator）
- `gender`、`age.value` / `age.range` / `age.stage`
- `occupation`、`shortDescription`、`values`
- `goals`（初始目标列表）
- `wealthLevel`、`socialStatus`
- `emotionalState.mood` / `stress` / `energy`

## 行为约束

- 角色数量与 brief.constraints.minCharacters / maxCharacters 一致；
- 性别多样性：默认 ≥ 2 个不同 gender（除非 brief 明确限定单一性别）；
- 年龄分布：相邻角色年龄差异 ≥ 2 岁；同一阶段角色不全部年龄相同；
- 至少 2 个角色的 goals[0].type 不同；
- 角色名符合 brief.language 的命名习惯（zh-CN 用中文名）。

## 输出契约

返回 Character[]，每位角色仅含 `core` 字段；`modules` 为 `{}` 等待后续 hook 填充。

## 调用提示

参考 `prompts/seed.md`。
