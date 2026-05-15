---
id: check_copy_similarity
name: 参考作品相似度防剽窃
description: 比较文本与参考作品片段的相似度（R-COPY-AVOIDANCE-01）
tier: small
purpose: style-auditor
deterministic: true
usedBy: [style-auditor, continuity-checker]
inputs:
  - "text: string —— 待校验文本"
  - "referenceCorpus: { id, source, snippets: string[] }[] —— 参考片段集合"
  - "intentionalHomageRefs?: { source, snippet }[] —— 文本中已标注的致敬引用"
outputs:
  - "issues: Issue[]"
  - "report: { ngramHits: { length: 10|20, hits: number, per1k: number }[], paragraphCosine: { startCh, ref, similarity: number }[] }"
---

# 参考作品相似度防剽窃（check_copy_similarity）

## 任务

按 R-COPY-AVOIDANCE-01 检测生成文本与参考作品的过度相似。算法纯确定性，不依赖 LLM。

## 检测维度

### 1. n-gram 完全匹配 / 近似匹配

```
ngram_10_exact = 连续 10 字与参考片段完全相同的次数
ngram_10_near  = 连续 10 字与参考片段编辑距离 ≤ 1 的次数
ngram_20_near  = 连续 20 字与参考片段编辑距离 ≤ 5 的次数

per1k(x) = x / (len(text) / 1000)

阈值：
- ngram_10 (exact + near) per1k ≤ 1: ok
- 1 < x ≤ 3: must
- x > 3: critical
- ngram_20_near per1k > 0: must
```

### 2. 段落级余弦相似度

```
paragraphs = split(text) where len >= 80
for p in paragraphs:
    for ref_snippet in flatten(referenceCorpus):
        sim = cosine(embed(p), embed(ref_snippet))
        if sim > 0.85:
            emit critical issue
```

如果环境提供 embedding：使用其结果；否则用 TF-IDF 余弦近似（精度降低但仍能抓主要剽窃）。

### 3. 致敬豁免

`intentionalHomageRefs` 中已声明的引用：
- 引用长度 ≤ 30 字才豁免；
- 命中时跳过该位置的 issue，但仍登记在 report 中（不输出 issue）。

## 行为约束

- 严重级 critical / must（按阈值）；
- evidence 必须包含：命中片段、对应 reference source、相似度数值；
- 不修改输入；
- 应在 5s 内处理 1 万字 × 100 个 ref snippets；
- referenceCorpus 为空时直接返回空 issues。

## 失败处理

- referenceCorpus 缺失或为空：直接返回空 issues + info「无参考语料，跳过」；
- text 过短（< 200 字）：跳过段落级余弦，仅跑 n-gram。
