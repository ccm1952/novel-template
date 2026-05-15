---
id: detect_continuity_issues
name: 检测一致性问题
description: 对照 WorldSnapshot / Bible / 已有 Event，找出场景或章节文本中的事实 / 时间 / 关系矛盾
tier: small
purpose: continuity-checker
deterministic: false
usedBy: [continuity-checker]
inputs:
  - "text: string —— 待校验文本（场景或全文）"
  - "snapshot: WorldSnapshot"
  - "characters: Character[]"
  - "relationships: Relationship[]"
  - "eventsRecent?: Event[] —— 最近 N 个事件，用作因果约束"
  - "chapters?: Chapter[] —— 长篇模式必填，用于 R-LONGFORM-CHRONOLOGY-01 跨章时间校验"
  - "lengthCategory?: flash | short | novella | novel —— 用于决定是否启用长篇检测分支"
outputs:
  - "issues: Issue[]"
---

# 检测一致性问题（detect_continuity_issues）

## 任务

枚举文本中所有可能违反硬规则（R-FACT、R-TIME、R-PRESENCE、R-REL、R-GOAL、R-AGE）的点位，输出 Issue 列表。

## 检测覆盖

1. **R-FACT-01**：文本中提及的事实（地名、所有权、谁说过什么、是否到过哪里）是否与 snapshot / events 一致；
2. **R-TIME-01**：事件时间是否单调、是否在合理范围内；
3. **R-PRESENCE-01**：同一角色是否同时在两个地方；某角色是否出现在 participantIds 之外；
4. **R-REL-01**：行为 / 台词是否与 Relationship.metrics 一致；
5. **R-GOAL-01**：重大决策是否能追溯到 active goal；
6. **R-AGE-01**：行为是否符合年龄阶段；
7. **R-LONGFORM-CHRONOLOGY-01**（长篇）：跨章 storyTime 跳跃必须有显式 `time_skip` 事件支撑；time_skip 的 from / to 必须严格等于相邻两章的 storyTimeEnd / storyTimeStart。

## 行为约束

- **可解释**：每条 issue 都附 `evidence` 字段（指向冲突的 snapshot 字段或事件 ID）；
- **不重复**：同 ruleId + 同 location 不重复输出；
- **不修改**：本 Skill 仅产出 issue，不改任何输入。

## 输出要求

- 严重级映射：违反硬规则 → critical 或 must；
- location 类型可为 paragraph / line / scene / character / relationship；
- suggestion 中文，给出具体修复方向。

## 失败处理

- snapshot 为空：返回一条 critical issue `{ruleId: "internal", message: "缺少 WorldSnapshot"}`。
