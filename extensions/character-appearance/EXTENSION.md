---
id: ext.character.appearance
name: 角色外貌模块
kind: agent_module
version: 0.1.0
specVersion: ">=0.1.0 <1.0.0"
description: 为角色填充外貌、体态、气质、着装、招牌细节。
tags: [character, appearance]
extends:
  agent: character-designer
provides:
  hook: appearance
priority: 50
dependsOn:
  - { id: ext.character.base, version: "^0.1.0" }
---

# 角色外貌模块

## 写入字段（Character.modules.appearance）

- `face`：面部基础（眉眼 / 肤色 / 表情常态）
- `body`：身高 / 体型 / 体态
- `aura`：气质标签（中文）
- `dressing`：着装风格（与 wealthLevel / socialStatus / occupation 自洽）
- `signature`：招牌细节（如"总爱把袖子卷到肘部"）

## 约束

- 描写避免性别化刻板印象；
- dressing 必须与 wealthLevel 大致匹配（如 wealthLevel=10 不能"常穿名牌"）；
- 不超出 WorldSetting 的时代（不要让民国故事里有人穿羽绒服）；
- signature 至少 1 项，便于后续描写复现。
