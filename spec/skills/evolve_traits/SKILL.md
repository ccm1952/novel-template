---
id: evolve_traits
name: 演化角色特质
description: 按事件对角色 traits / wealthLevel / socialStatus 做增量更新；规则化、可预测
tier: small
purpose: voicer
deterministic: true
usedBy: [scene-writer (内部), 章节落盘流程]
inputs:
  - "character: Character"
  - "event: Event —— 已 commit 的事件"
outputs:
  - "delta: 各特质 / 数值字段的增量（traits、wealthLevel、socialStatus、emotionalState 中变化项）"
  - "rationale: 中文解释"
---

# 演化角色特质（evolve_traits）

## 任务

把一个 Event 转化为对角色状态的可解释增量。这是事件源驱动的核心 Reducer。

## 行为约束

- **规则化优先**：尽量按预定义规则映射，不依赖 LLM：
  - 经历重大背叛 → trust 基线 -0.2，多疑 +0.15
  - 连续 N 个事件中物质上升 → wealthLevel + dW
  - 长期负面经历 → stress + 0.1，emotional.mood 偏负
- **数值有界**：所有 delta 不得使最终值超出 schema 上下界；
- **可解释**：rationale 字段必须明确说明"哪个事件 → 哪个 trait 变化 → 多少"；
- **不替别人改**：本 Skill 只更新单个角色；多角色变更分别调用。

## 调用形态

- 通常在事件 commit 后由章节落盘流程调用，对在场角色批量执行；
- 也可在 BeatPlanner 中用作"预演"，不写盘。

## 输出要求

返回 `delta`，编排器把它转化为 Event.consequences 中的 set / inc 操作，落入 events.jsonl。

## 失败处理

- event.consequences 不含可影响该角色的内容：返回空 delta + rationale="无影响"。
