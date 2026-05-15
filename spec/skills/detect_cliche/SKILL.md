---
id: detect_cliche
name: 陈词滥调与口语化词频统计
description: 统计场景中流行语 / 烂俗比喻 / 滥用副词的密度，对应 S-CLICHE-01
tier: small
purpose: style-auditor
deterministic: true
usedBy: [style-auditor]
inputs:
  - "text: string —— 场景正文"
  - "styleProfile: StyleProfile"
  - "cliche_lexicon?: { internetSlang: string[], cliches: string[], fillerAdverbs: string[] }"
outputs:
  - "report: { internetSlangPer1k, clichePer1k, fillerAdverbsPer1k, total: number }"
  - "issues: Issue[]"
---

# 陈词滥调与口语化词频统计（detect_cliche）

## 任务

分别统计以下三类的密度（每千字次数）：

1. **internetSlang**：网络流行语 / 时代敏感词（默认词表 + StyleProfile.lexical.avoidWords）；
2. **cliches**：烂俗比喻 / 套话（默认词表，「心如刀绞」「眼睛像两泓秋水」等）；
3. **fillerAdverbs**：「真的 / 其实 / 简直 / 非常 / 特别 / 着实」等滥用副词。

## 阈值（默认）

| 类别 | 默认 |
|---|---|
| internetSlangPer1k | ≤ 0.2 |
| clichePer1k | ≤ 0.5 |
| fillerAdverbsPer1k | ≤ 4 |

当 StyleProfile.narrativeVoice.humor = playful 时，fillerAdverbsPer1k 上限自动上浮到 8。

## 输出形如

```json
{
  "internetSlangPer1k": 0.0,
  "clichePer1k": 1.2,
  "fillerAdverbsPer1k": 5.0,
  "issues": [
    {
      "ruleId": "S-CLICHE-01",
      "severity": "should",
      "category": "style",
      "location": {"type": "scene", "ref": "scene-..."},
      "message": "烂俗比喻密度 1.2/1k 高于阈值 0.5。",
      "evidence": [{"kind": "snippet", "snippet": "心如刀绞 / 万箭穿心 ..."}]
    }
  ]
}
```

## 行为约束

- 纯确定性词表匹配 + 简单形态学；
- 仅扫描叙述部分；对白部分对副词阈值放宽 50%；
- 不修改输入。

## 失败处理

- 词表加载失败：使用内置最小词表 + 给出 info issue「词表降级」。
