# 章节卡片：`{{chapterId}}`

> 与 `schemas/Chapter.schema.json` 一一对应。可作为人类策划章节时的可读视图，或 AI 输出的 Markdown 渲染。

---

## 基本信息

- **章节 ID**：`{{chapterId}}`
- **顺序号**：`{{index}}`
- **标题**：`{{title}}`
- **状态**：PLANNED / BEATS_READY / DRAFTING_DONE / AI_VALIDATED / AWAITING_HUMAN / HUMAN_DISCUSSING / HUMAN_REQUESTED_REVISION / REVISING / ESCALATED_TO_HUMAN / CONFIRMED / PERSISTED
- **修订版本**：v`{{currentDraftVersion}}`

---

## 时间与空间

- **故事时间区间**：`{{storyTimeStart}}` → `{{storyTimeEnd}}`
- **主要发生地**：`{{primaryLocation}}`

---

## 角色

- **在场**：`{{participantIds}}`
- **视角（pov）**：`{{pov}}`

---

## 与大纲的关系

- **所属幕**：`{{actId}}`
- **幕中位置**：setup / development / turn / climax / resolution
- **覆盖的大纲节点**：`{{outlineNodeIds}}`

---

## 叙事目的

`{{purpose}}`

---

## 期望

- **张力等级**：`{{tensionLevel}}` / 5
- **预估字数**：`{{estimatedWords}}`
- **期望冲突**：
  - `{{conflict1}}`
- **期望状态变化**：
  - `{{consequence1}}`

---

## 节拍列表 Beat IDs

| Beat ID | 一句话目的 |
|---|---|

---

## 场景列表 Scene IDs（draft）

| Scene ID | beatId | 草稿版本 | 状态 |
|---|---|---|---|

---

## 审稿信息

- **关联 ReviewSession**：`{{reviewSessionId}}`
- **讨论轮数**：`{{discussionRoundCount}}` / `{{maxDiscussionRounds}}`
- **最终确认者**：`{{finalConfirmedBy}}`
- **确认时间**：`{{confirmedAt}}`

---

## 备注

`{{notes}}`
