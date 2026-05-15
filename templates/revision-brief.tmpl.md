# 修订建议填空表

> 人类作家给 AI 的修订指令。可在 HITL 阶段直接复制并填空。最终 artifact 需以 JSON 形式落入 `drafts/<chapterId>/revision-briefs/<id>.json`，由 ReviewerLiaison 协助产出。

---

## 基础信息

- **修订 brief ID**：`{{briefId}}`（如 `rb-001`）
- **章节 ID**：`{{chapterId}}`
- **针对的草稿版本**：v`{{appliesToDraftVersion}}`
- **提交者**：`{{author}}`
- **总体意图**（overallIntent）：accept / minor_fix / rewrite / discuss / abort

---

## 整章备注（globalNote）

`{{globalNote}}`

---

## 修订条目 items

### Item 1：`{{itemId-01}}`

- **目标 target**
  - type：scene / paragraph / line / character / fact / dialogue / structure / chapter_level
  - ref：（如 `scene-ch-ep01-02` 或 `scene-ch-ep01-02:para-3`）
- **问题 issue**：

  > （用 1-3 句话说明你为什么觉得这里需要改）

- **建议 suggestion**：（可选）

  > （你希望怎么改）

- **期望结果 expectedOutcome**：（可选）

  > （改完后这段应该达成什么效果）

- **修订约束 constraints**：（可选，列表）
  - 例：保留 XX 的台词
  - 例：不增加新角色
- **严重级 severity**：must（必须修）/ should（建议修）/ nice（锦上添花）

### Item 2：`{{itemId-02}}`

（同上）

---

## 引用上一轮讨论（可选）

- 关联消息 ID：`{{messageIds}}`

---

## 自检

- [ ] 至少有一个 item（除非 overallIntent = accept / abort）。
- [ ] 所有 must item 都尽量具体到 paragraph / line。
- [ ] severity 与 overallIntent 自洽：
  - overallIntent = rewrite → 至少一条 must；
  - overallIntent = minor_fix → 至少一条 should，没有 must；
  - overallIntent = discuss → 不应触发 Reviser，本表通常不填具体 items。
