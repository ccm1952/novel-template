---
id: final-qa
name: 终审评分量表
stage: qa
appliesTo: 全部已 PERSISTED 章节 + state/events.jsonl + Story Bible
passThreshold: 0.80
weights:
  全文事实一致: 0.20
  结局可达性闭合: 0.15
  人物弧线落实: 0.15
  关系演化合理: 0.10
  伏笔回收: 0.10
  整体节奏: 0.10
  风格统一: 0.10
  主题表达: 0.10
---

# 终审评分量表

整部小说交付前的最后一次评分。比单章节更严格。

## 维度说明

### 全文事实一致（0.20）

| 分段 | 说明 |
|---|---|
| 1.0 | events.jsonl 重放与 current.json 完全一致；正文与 Bible 无矛盾 |
| 0.75 | 个别小不一致已被标记但不影响阅读 |
| 0.5 | 多处中等不一致 |
| 0 | 出现严重事实穿帮 |

### 结局可达性闭合（0.15）

StoryOutline.ending 与 manuscript 的实际结局是否匹配；characterEndStates 是否被全部达成。

### 人物弧线落实（0.15）

每个主角的 Character.modules.arc 转折点是否在正文中可识别地落实。

### 关系演化合理（0.10）

Relationship.history 的关键节点是否在正文中有对应事件；不允许"突变"未被解释。

### 伏笔回收（0.10）

WorldSnapshot.openHooks 是否在结尾被清空（或显式标记 deferred 到续作）。

### 整体节奏（0.10）

按全文做 pace_check，张力曲线是否合理。

### 风格统一（0.10）

各章节风格是否一致；不应有某章节风格突变（除非 styleOverride 明示）。

### 主题表达（0.10）

themes 是否在结局得到表达（不必直说，但必须可识别）。

## 触发 retry 的情形

- 任意 critical issue 存在；
- overall < 0.80；
- 结局未闭合。

## 输出格式

```jsonc
{
  "dimensions": {...},
  "overall": 0.87,
  "narrativeReason": "中文综合点评",
  "missedOutlineNodes": [...],
  "openHooksRemaining": [...],
  "criticalIssues": [...],
  "recommendation": "proceed / retry_chapter:<id> / abort"
}
```
