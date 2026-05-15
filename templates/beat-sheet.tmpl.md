# Beat Sheet：`{{chapterId}}`

> 单章节的 Beat 列表填空表。最终 artifact 需以 JSON 形式落入 `beats/<chapterId>.json`。

---

## 章节回顾

- 章节 ID：`{{chapterId}}`
- 标题：`{{chapterTitle}}`
- 时间区间：`{{storyTimeStart}} → {{storyTimeEnd}}`
- 在场角色：`{{participantIds}}`
- 叙事目的：`{{chapterPurpose}}`
- 张力等级：`{{chapterTension}}`
- 覆盖的大纲节点：`{{outlineNodeIds}}`

---

## Beat 列表

### Beat 1：`{{beatId-01}}`

- **场景标题（可选）**：
- **故事时间**：
- **持续时间**：
- **地点**：
- **在场角色**：
- **视角**：
- **目的（purpose）**：
- **推进的大纲节点**：
- **冲突 conflictHooks**：
  - 类型 / 涉及角色 / 强度 1-5：
- **期望状态变化 expectedStateDeltas**：
  - 描述 / 目标角色 / kind：
- **情绪 moodTarget**：
- **张力等级**：1-5
- **预估字数**：
- **开场钩子 openingHook**：
- **收尾 closingHook**：
- **回收伏笔 callbacks**：
- **埋下伏笔 foreshadows**：
- **备注**：

### Beat 2：`{{beatId-02}}`

（同上）

---

## 自检

- [ ] Beat 之间故事时间单调递增。
- [ ] 所有 Beat 的 participantIds ⊆ 章节 participantIds。
- [ ] 全部 Beat 的 outlineNodeIds 并集 ⊇ 章节 outlineNodeIds。
- [ ] 至少一个 Beat 张力 ≥ 章节张力 - 1。
- [ ] 各 Beat 的 expectedWords 之和与章节 estimatedWords 偏差 ≤ 20%。
