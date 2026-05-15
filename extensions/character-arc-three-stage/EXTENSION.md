---
id: ext.character.arc.three-stage
name: 角色弧线模块（三段式）
kind: agent_module
version: 0.1.0
specVersion: ">=0.1.0 <1.0.0"
description: 起点 → 中段转折 → 终点的三段式角色弧线。
tags: [character, arc, three-stage]
extends:
  agent: character-designer
provides:
  hook: arc
priority: 50
dependsOn:
  - { id: ext.character.base, version: "^0.1.0" }
skills:
  - generate_character_arc
---

# 角色弧线模块（三段式）

## 写入字段（Character.modules.arc）

- `theme`：弧线主题（"信任的代价"、"成熟"、"放下"等）
- `shape`：positive / negative / flat / corruption / redemption / disillusionment
- `fromState`：起点摘要（含主导特质 / 主目标 / wealthLevel）
- `toState`：终点摘要
- `turningPoints`：3-5 个转折点（短篇 1-2 个），每个含 storyTime、summary、drivenBy、expectedEffect、tensionLevel

## 约束

- shape 与 themes 不矛盾（如 themes 含"和解"则 shape 多为 redemption / positive）；
- 转折点必须能从 background / personality 推到；
- 至少 1 个转折包含"反向波动 / 代价"，避免单向上扬或单向堕落；
- toState 必须与 StoryOutline.ending.characterEndStates[this] 一致（若 outline 已存在）。
