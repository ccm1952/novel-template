---
id: voice_consistency_check
name: 角色声音一致性检查
description: 检查某段台词 / 内心独白是否符合该角色的人设
tier: small
purpose: voice-check
deterministic: false
usedBy: [scene-writer, reviser, continuity-checker]
inputs:
  - "characterId: 角色 ID"
  - "character: Character 完整档案"
  - "utterances: 列表，每项含 text 与 type（dialogue / thought / action）"
outputs:
  - "score: 0-1"
  - "issues: Issue[]"
---

# 角色声音一致性检查（voice_consistency_check）

## 任务

判断一组台词 / 内心活动是否与角色档案（personality、speech、values、age、wealth、modules.speech 等）一致。

## 检测点

1. 用词层级与 modules.speech.registerLevel 不符；
2. 口头禅 / 修辞偏好与 modules.speech 设定矛盾；
3. 内容触发 R-AGE 不符（如儿童说大人话，反之亦然）；
4. 触及该角色明显 OOC（out-of-character）的内容；
5. 性格特质（如 introvert）与发言频次 / 长度不符。

## 行为约束

- 返回 0-1 评分 + Issue 列表；
- score < 0.7 必须产出至少一条 issue；
- Issue.severity：明显 OOC → must；轻微偏离 → should；微调建议 → nice。

## 失败处理

- character.modules.speech 缺失：仅基于 personality + age 做粗判，score 上限 0.85。
