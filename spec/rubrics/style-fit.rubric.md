---
id: style-fit
name: 风格符合度量表
stage: ai-validation
secondaryStage: qa
appliesTo: SceneDraft / 全文
passThreshold: 0.75
weights:
  叙述声音: 0.20
  句子节奏: 0.15
  对白自然度: 0.15
  修辞契合: 0.15
  词汇层级: 0.10
  视角稳定: 0.15
  整体节奏: 0.10
---

# 风格符合度量表

由 StyleAuditor 调用 `score_text_style` 评估时使用。

## 维度说明

### 叙述声音（0.20）

narrativeVoice（基调、距离、抒情度、幽默）是否与 StyleProfile.narrativeVoice 吻合。

### 句子节奏（0.15）

平均句长、长短句比例是否落在 StyleProfile.syntax.sentenceLength 容差区间。

### 对白自然度（0.15）

对白是否符合 StyleProfile.dialogue（naturalness、tagStyle、useActionBeats）。

### 修辞契合（0.15）

比喻 / 修辞密度是否符合 StyleProfile.rhetoric。

### 词汇层级（0.10）

是否符合 StyleProfile.lexical.registerLevel；preferredWords / avoidWords 的命中度。

### 视角稳定（0.15）

是否违反 StyleProfile.pov；S-POV-01 触发记 0.5 以下。

### 整体节奏（0.10）

pacing 与 StyleProfile.pacingStyle 一致。

## 触发提示性 issue 的情形

- 任意维度 < 0.6：产出 should 级 issue；
- 任意维度 < 0.4：产出 must 级 issue。

## 输出格式

```jsonc
{
  "dimensions": {...},
  "overall": 0.81,
  "issues": [...]
}
```
