# Rubric 评分量表集合

每个 Rubric 是一份**多维度评分量表**，用作 Director 在对应 Gate 给分的参照。每份 rubric 给出：

- 评估对象（artifact 类型）
- 评估维度列表
- 每个维度的 0-1 分位段语义
- 权重（默认等权）
- 通过阈值（默认 0.75 / 0.8）

Rubric 由 LLM-as-judge 使用：通过给 LLM 喂"评估对象 + rubric"，要求其按维度结构化输出分数与理由。

## Rubric 文件命名

```
spec/rubrics/<rubric-id>.rubric.md
```

## 速查表

| Rubric | 适用 Gate | 评分对象 |
|---|---|---|
| `preparation` | Stage 1 Gate | Story Bible 全套 |
| `chapter-split` | Stage 1.5 Gate | Chapter[] |
| `scene-draft` | Stage 3.5 Gate | SceneDraft |
| `style-fit` | Stage 3.5 与 5 | SceneDraft / 全文 |
| `final-qa` | Stage 5 Gate | 全部成稿 + state |

## 通用约定

- 维度名用中文，便于 Director 与人类阅读；
- 维度按 0-1 评分；
- 0 ≤ overall ≤ 1，由各维度按权重加权得到；
- 0.85 以上视为优秀，0.75-0.85 通过，< 0.75 失败。
