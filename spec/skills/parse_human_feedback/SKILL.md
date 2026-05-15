---
id: parse_human_feedback
name: 解析人类反馈
description: 把人类自由文本反馈解析为结构化的 RevisionBrief
tier: small
purpose: reviewer-liaison
deterministic: false
usedBy: [reviewer-liaison]
inputs:
  - rawText: string —— 人类原话
  - chapterId: string
  - currentDraft: SceneDraft[]
  - currentIssues: Issue[]
outputs:
  - revisionBrief: RevisionBrief
  - confidence: number 0-1
  - clarifyingQuestions?: string[] —— 若解析不确定，给出待确认问题
---

# 解析人类反馈（parse_human_feedback）

## 任务

把人类的自由文本反馈精确解析为结构化的 `RevisionBrief`，便于 Reviser 自动化执行。

## 行为约束

- **忠实于原话**：不引申、不夸大；
- **target 精确**：尽量定位到 sceneId / paragraph / line；无法定位则用 chapter_level；
- **severity 推断**：
  - 包含"必须 / 一定 / 不能"等强烈词 → must
  - 包含"建议 / 可以 / 或许" → should
  - 包含"如果方便 / 锦上添花" → nice
- **保留原文**：必须在 `rawText` 字段保留人类原话；
- **不确定就反问**：confidence < 0.6 时，输出 `clarifyingQuestions` 让 Liaison 反问人类。

## 输出要求

- RevisionBrief 通过 schema 校验；
- overallIntent 与具体 items 的严重级一致（如 items 全是 nice，overallIntent 不该是 rewrite）。

## 失败处理

- rawText 太短 / 含糊（< 10 字）：返回 `overallIntent: "discuss"`，附 clarifyingQuestions = ["能否具体说明想改哪里？"]。
