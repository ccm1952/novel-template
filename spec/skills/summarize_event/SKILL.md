---
id: summarize_event
name: 抽取场景事件
description: 把已 CONFIRMED 的章节正文压缩为结构化 Event（含 consequences）
tier: medium
purpose: summarizer
deterministic: false
usedBy: [章节落盘流程]
inputs:
  - chapter: Chapter
  - sceneDrafts: SceneDraft[]
  - worldSnapshot: WorldSnapshot
outputs:
  - events: Event[] —— 通常一个章节产出 1 个 chapter_confirmed + N 个 scene_confirmed
---

# 抽取场景事件（summarize_event）

## 任务

把章节的成稿文本浓缩成结构化的 Event 数组，包括：

1. **客观摘要**：每个场景的关键事实点（谁在哪里做了什么，结果如何）；
2. **后果（consequences）**：以 `set / add / remove / inc / mul / merge / relation_update` 操作对 WorldSnapshot 的具体修改；
3. **因果链**：本事件由哪些前置事件触发；
4. **信息传播**：哪些角色知道、哪些不知道。

## 行为约束

- **只用文本中明确发生的**：不臆造、不推断未写出的事实；
- **数值变化要保守**：除非文本明确给出（"林晓家中彩票中了 100 万"），否则不要随意修改 wealthLevel；
- **关系变化要有依据**：必须能在文本中找到对应描写；
- **secrets 要明确**：若是秘密事件，正确填写 `informationPropagation.secret = true` 与 `knownBy` 名单；
- **不超出输入字段**：consequences 只能修改已存在的字段路径。

## 输出要求

输出严格符合 `schemas/Event.schema.json` 的数组：

- 1 个 kind=`chapter_confirmed` 的总结事件（causes 引用本章所有 scene_confirmed）；
- N 个 kind=`scene_confirmed` 的事件（每个场景一个）；
- realIndex 由调用方填充（追加到 events.jsonl 时自增）。

## 失败处理

- 文本与 Beat.expectedStateDeltas 严重背离：产出 events 时附 `tags: ["misalignment"]`，由 Director 在 qa 阶段复查。
