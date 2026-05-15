---
id: detect_sensory_balance
name: 感官多样性统计
description: 统计场景中各感官描写的分布，对应 S-SENSORY-01
tier: small
purpose: style-auditor
deterministic: false
usedBy: [style-auditor]
inputs:
  - "text: string —— 场景正文"
  - "styleProfile: StyleProfile"
outputs:
  - "report: { distribution: { visual, auditory, olfactory, tactile, gustatory, internal: number }, dominantSensory: string, totalSensoryHits: number }"
  - "issues: Issue[]"
---

# 感官多样性统计（detect_sensory_balance）

## 任务

把场景文本中的「感官触发短语」分类计数：

- visual（视觉：光、色、形）；
- auditory（听觉：声音、节奏、回响）；
- olfactory（嗅觉：气味、味道意义上的「气」）；
- tactile（触觉：温度、纹理、压力、痛觉）；
- gustatory（味觉：苦、甜、咸、辣……）；
- internal（心理感受：紧绷、晕眩、慌乱，与五感分离）。

## 阈值（默认）

- 场景字数 ≥ 400：至少 2 种感官；
- 场景字数 ≥ 800：至少 3 种感官；
- 任意单一感官占比 ≤ 0.7；
- StyleProfile.sensoryEmphasis 中列出的感官至少应有 2 种出现。

## 输出

```json
{
  "distribution": { "visual": 12, "auditory": 5, ... },
  "dominantSensory": "visual",
  "totalSensoryHits": 22,
  "issues": [{ "ruleId": "S-SENSORY-01", ... }]
}
```

## 行为约束

- 严重级：should；当 visual 占比 > 0.9 时升级为 must（视觉单调）；
- 计数不区分叙述部分与对白；
- 不修改原文。

## 失败处理

- 文本过短（< 100 字）：返回空 distribution + info issue「文本过短，未触发感官检测」。
