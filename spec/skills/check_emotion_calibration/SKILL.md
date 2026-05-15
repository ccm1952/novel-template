---
id: check_emotion_calibration
name: 情绪强度校准
description: 校验场景中各角色的「外在表演强度」与 WorldSnapshot 中其「内在情绪强度」一致，对应 S-EMOTION-CALIBRATION-01
tier: small
purpose: style-auditor
deterministic: false
usedBy: [style-auditor, continuity-checker]
inputs:
  - "text: string —— 待校验场景文本"
  - "snapshot: WorldSnapshot —— 当前 storyTime 的快照"
  - "beat?: Beat —— 当前 Beat（用于 expectedStateDeltas 例外）"
  - "participants: string[] —— 在场角色 ID"
outputs:
  - "report: { perCharacter: { characterId, expected, observed, severity }[] }"
  - "issues: Issue[]"
---

# 情绪强度校准（check_emotion_calibration）

## 任务

按 S-EMOTION-CALIBRATION-01 评估每位在场角色「外在表现强度」与「内在 emotionalState」的匹配度。

## 评估维度

对每位 character_id ∈ participants：

1. **EXPECTED**：从 `snapshot.characters[character_id].emotionalState` 读取
   - `stress`（0-1）；
   - `energy`（0-1）；
   - `emotion`（标签，如「悲伤 / 愤怒 / 平静 / 紧绷 / 麻木」等）。
2. **OBSERVED**：从文本中抽取该角色的：
   - 平均台词长度；
   - 高激活信号密度（呼吸急促、手抖、心跳、握紧、踉跄……）；
   - 调侃 / 自嘲句的密度；
   - 修饰链长度（连续 5 字以上修饰性形容词）。
3. **MISMATCH 判定**：

| EXPECTED | OBSERVED 红线 |
|---|---|
| stress ≥ 0.7 | 单条平静台词 > 30 字；舒缓内心独白连续 > 2 段 |
| stress ≤ 0.3 且 energy ≥ 0.5 | 连续高激活信号（≥ 3 个）|
| emotion ∈ {悲伤, 抑郁} | 调侃 / 自嘲句 > 3 处 |
| emotion = 愤怒 且 stress ≥ 0.6 | 5 字以上修饰链 |

## 例外（合法转折）

- 若 `beat.expectedStateDeltas` 中存在与该角色相关的 emotionShift（从 X 转到 Y），允许该场景内出现这种「过渡」表现，不视为 MISMATCH；
- 若文本中明确写出引发情绪转折的触发事件（如 beat.conflictHooks 命中），同样视为合法。

## 输出形如

```json
{
  "perCharacter": [
    {
      "characterId": "ch-002",
      "expected": {"stress": 0.85, "emotion": "紧绷"},
      "observed": {"avgDialogueLen": 42, "highActivationSignals": 0},
      "severity": "should"
    }
  ],
  "issues": [
    {
      "ruleId": "S-EMOTION-CALIBRATION-01",
      "severity": "should",
      "category": "character_voice",
      "location": {"type": "character", "ref": "ch-002"},
      "message": "角色 ch-002 的内在 stress=0.85 但文本中表现平静（平均台词 42 字 / 无激活信号）。",
      "evidence": [{"kind": "snapshot_field", "ref": "characters/ch-002/emotionalState"}],
      "suggestion": "缩短平静台词；加入 1-2 处呼吸 / 手部 / 视线的高激活信号。"
    }
  ]
}
```

## 行为约束

- 严重级映射：1 项红线触发 should；2 项及以上 must；
- 仅对 emotionalState 非空的角色进行评估；
- 不修改输入。

## 失败处理

- 角色 emotionalState 缺失：跳过该角色并附 info issue「emotionalState 缺失」。
