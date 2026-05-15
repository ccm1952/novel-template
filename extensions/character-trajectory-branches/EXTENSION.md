---
id: ext.character.trajectory.branches
name: 角色发展分支模块
kind: agent_module
version: 0.1.0
specVersion: ">=0.1.0 <1.0.0"
description: 主线 + 备选分支的角色发展轨迹，便于 HITL 切换 / 中途插入剧情时参考。
tags: [character, trajectory, branches]
extends:
  agent: character-designer
provides:
  hook: trajectory
priority: 50
dependsOn:
  - { id: ext.character.base, version: "^0.1.0" }
  - { id: ext.character.arc.three-stage, version: "^0.1.0" }
---

# 角色发展分支模块

## 写入字段（Character.modules.trajectory）

- `mainLine`：主线（与 arc 一致的发展轨迹）
- `branches`：备选分支（1-3 条），每个含：
  - `id`、`label`、`summary`
  - `divergencePoint`：与主线分歧的位置（指向 outline.nodeId 或 arc.turningPoint.id）
  - `endStateSketch`：如果走这条分支，结局会是什么样
  - `probability`：作者主观给的可能性（0-1）
  - `triggers`：什么样的剧情发展会切到这条分支

## 用途

- 作者在 HITL 阶段决定"换一种走法"时，可直接引用某条 branch；
- ChapterSplitter / PlotArchitect 在执行修订时优先在 branches 中找最近匹配；
- Director 在终审时可对比 mainLine 与已成稿的吻合度。

## 约束

- branches ≤ 3 条；
- 每条 branch 的 endStateSketch 必须与角色 arc.toState 不同；
- triggers 至少 1 项可识别的剧情元素（如"如果失去信任"）。
