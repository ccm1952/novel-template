---
id: split_chapters
name: 章节拆分
description: 把 StoryOutline 拆分为有顺序、有时间区间的 Chapter[]
tier: medium
purpose: chapter-splitter
deterministic: false
usedBy: [chapter-splitter]
inputs:
  - outline: StoryOutline
  - characters: Character[]
  - relationships: Relationship[]
  - worldSetting: WorldSetting
  - constraints: { minChapters, maxChapters, expectedWordsPerChapter }
outputs:
  - chapters: Chapter[]
---

# 章节拆分（split_chapters）

## 任务

将大纲节点合理分组为章节，每个章节有明确的时间区间、在场人物、张力等级、叙事目的。

## 行为约束

- **覆盖所有 keyNode**：所有 `outline.nodes` 中 `isKeyNode=true` 的节点必须落到至少一章；
- **时间单调不重叠**：章节按 storyTimeStart 升序排列；
- **角色可达性**：章节的 participantIds 必须在该 storyTime 内有效（年龄、是否已死亡 / 缺席）；
- **张力曲线合理**：连续 3 章不能全 1 级；高潮章节在数组的 65-85% 位置；
- **字数均衡**：相邻章节 estimatedWords 比值 ≤ 3；
- **数量约束**：在 constraints 给定的区间内；MVP 短篇 3-6 章；
- **actPosition 一致**：每章 actPosition 应反映其在 acts 中的位置。

## 输出要求

返回 Chapter[]，可直接作为 chapters/chapters.json 的内容。每个 Chapter.status 初始化为 `PLANNED`。

## 失败处理

- 无法在约束内覆盖所有 keyNode：返回 `{ ok: false, error: { code: "CANNOT_COVER_KEYNODES", uncovered: ["node-xxx"] } }`。
