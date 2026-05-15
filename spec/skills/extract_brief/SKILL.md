---
id: extract_brief
name: 抽取立项简报
description: 从用户自由文本中抽取并结构化为 StoryBrief
tier: medium
purpose: extract_brief
deterministic: false
usedBy: [intake]
inputs:
  - text: string —— 用户的自由文本
  - preferredLanguage?: zh-CN | zh-TW | en-US
outputs:
  - brief: StoryBrief
  - confidence: number 0-1
  - inferredFields: string[] —— 列出哪些字段是推断得来
---

# 抽取立项简报（extract_brief）

## 任务

把用户的自由文本（写作意图、灵感、参考、约束）解析为合法的 `StoryBrief`。

## 行为约束

- 优先抽取**用户实际表达**的内容；
- 对未提及的必填字段（genre、premise、themes 至少 1 条）：给出**合理且保守**的推断（如基于关键词"高三、教室"推断 genre=校园群像）；
- 推断字段必须列入 `inferredFields`；
- `targetWords` 缺失时按 lengthCategory 推断（flash 1500 / short 8000 / novella 30000 / novel 80000）；
- 不臆造参考作品；不臆造作者偏好。

## 输出要求

返回严格符合 `schemas/StoryBrief.schema.json` 的 brief，加上 `confidence`（自评）与 `inferredFields`（透明性）。

## 失败处理

- 文本长度 < 20 字：返回 `{ ok: false, error: { code: "INPUT_TOO_SHORT" } }`；
- 完全无法解析：返回最小可用 brief，附 `confidence: 0.2` 与所有字段进 `inferredFields`。
