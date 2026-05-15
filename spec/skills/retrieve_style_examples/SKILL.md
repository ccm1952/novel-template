---
id: retrieve_style_examples
name: 检索风格范例
description: 按当前场景类型 / 情绪检索与之相符的 StyleProfile.exampleSnippets
tier: small
purpose: style-retrieval
deterministic: false
usedBy: [scene-writer, style-curator]
inputs:
  - "styleProfile: StyleProfile"
  - "sceneType: 场景类型，如 日常 / 冲突 / 抒情 / 推理（可选）"
  - "mood: 情绪标签（可选）"
  - "k: 返回数量上限，默认 3（可选）"
outputs:
  - "snippets: 列表，每项含 id / text / sceneType / tags / score"
---

# 检索风格范例（retrieve_style_examples）

## 任务

从 `StyleProfile.exampleSnippets`（或注册的扩展所附带的 snippet 集合）中检索与当前场景类型 / 情绪最相符的若干段落，供 Scene Writer 做 few-shot 参考。

## 行为约束

- **不复制粘贴**：检索出的 snippet 用于风格指引，不能被 Scene Writer 直接抄写为正文；
- **可向量化**：若调用方实现了 `embed` 接口，按 embedding 相似度排序；否则按 tag 重合度 + sceneType 匹配；
- **不跨 Project**：检索范围限定在当前 Project 启用的 StyleProfile + 其扩展的 snippet 集合；
- **避免重复**：返回的 k 条 snippet 不应高度重复。

## 失败处理

- 无可用 snippet：返回空数组 + `ok: true`，不报错。
