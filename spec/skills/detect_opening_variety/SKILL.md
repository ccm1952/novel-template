---
id: detect_opening_variety
name: 开篇多样性检测
description: 把场景 / 章节开篇分类，评估连续性与全篇分布，对应 S-OPENING-VARIETY-01
tier: small
purpose: style-auditor
deterministic: false
usedBy: [style-auditor]
inputs:
  - "scenes?: { id: string, openingText: string }[] —— 场景级输入（取每场景前 80-150 字）"
  - "chapters?: { id: string, openingText: string }[] —— 章节级输入（取每章前 200-300 字）"
  - "styleProfile: StyleProfile"
  - "lengthCategory: flash | short | novella | novel"
outputs:
  - "report: { perItem: { id, openingType }[], typeDistribution: { [type]: number }, runs: { type, ids[] }[] }"
  - "issues: Issue[]"
---

# 开篇多样性检测（detect_opening_variety）

## 任务

按 S-OPENING-VARIETY-01 对场景 / 章节开篇做分类与分布评估。

## 分类系统（7 类）

| 类型 | 触发特征 |
|---|---|
| WEATHER | 天气 / 季节 / 时令 描写为主（「雨打在窗上」「秋分前的早晨」） |
| ENVIRONMENT | 地点 / 房间 / 街道 / 静物 描写（「教室的最后一排靠窗」） |
| ACTION | 角色直接动作（「她推开门」「他把书摔在桌上」） |
| DIALOGUE | 直接以台词开篇（"——你来了。"） |
| INTERNAL | 内心独白 / 心理状态（「他突然觉得这个夏天太长」） |
| TIME_MARKER | 显式时间标注（「五月十二日，下午」） |
| OBJECT_CLOSEUP | 物体特写 / 道具登场（「桌角那盏台灯亮着，灯罩裂了一道缝」） |

## 检测流程

```
1. 对每个 item 的 openingText 调用 LLM 单次分类（含信心度）；
2. 统计 typeDistribution；
3. 扫描连续相同类型的 runs；
4. 按 lengthCategory 与 StyleProfile.structure.openingPreference 计算阈值；
5. 输出违规 runs 与超占比类型作为 issues。
```

## 阈值

| 维度 | flash / short | novella / novel |
|---|---|---|
| 连续同类型 should | 2 | 3 |
| 连续同类型 must | 3 | 4 |
| 单类型占比上限（非主导） | 0.6 | 0.6 |
| 单类型占比上限（StyleProfile 声明的主导类型） | 0.8 | 0.8 |

## 输出形如

```json
{
  "perItem": [
    {"id": "scene-ep01-01", "openingType": "WEATHER"},
    {"id": "scene-ep01-02", "openingType": "WEATHER"},
    {"id": "scene-ep02-01", "openingType": "WEATHER"}
  ],
  "typeDistribution": {"WEATHER": 3, "ACTION": 1, "DIALOGUE": 0, ...},
  "runs": [{"type": "WEATHER", "ids": ["scene-ep01-01", "scene-ep01-02", "scene-ep02-01"]}],
  "issues": [
    {
      "ruleId": "S-OPENING-VARIETY-01",
      "severity": "must",
      "category": "structure",
      "location": {"type": "scene", "ref": "scene-ep02-01"},
      "message": "连续 3 个场景以 WEATHER 类型开篇，阅读体验过于单调。",
      "evidence": [
        {"kind": "snippet", "ref": "scene-ep01-01"},
        {"kind": "snippet", "ref": "scene-ep01-02"},
        {"kind": "snippet", "ref": "scene-ep02-01"}
      ],
      "suggestion": "把 scene-ep02-01 改为 ACTION 或 OBJECT_CLOSEUP 开篇。"
    }
  ]
}
```

## 行为约束

- 单个场景 / 章节最多被分入 1 个 type；信心度 < 0.6 时附 fallback type；
- 不修改输入；
- 同一 run 只生成 1 条 issue（指向 run 中最后一个 id），evidence 列出所有同类型 ids。

## 失败处理

- scenes 与 chapters 均为空：返回空 report；
- 单项 openingText 过短（< 20 字）：跳过并记入 nice issue。
