---
id: check_location_travel
name: 旅行时长校验
description: 校验角色跨地点移动是否符合 WorldSetting.places.connections 中声明的合理时长（R-LOCATION-TRAVEL-01）
tier: small
purpose: longform-continuity-auditor
deterministic: true
usedBy: [longform-continuity-auditor, continuity-checker]
inputs:
  - "events: Event[] —— 全篇 events.jsonl"
  - "scenes: { sceneId, beatId, chapterId, storyTime, location, participantIds }[] —— 全篇场景索引"
  - "worldSetting: WorldSetting"
outputs:
  - "issues: Issue[]"
  - "report: { travelPaths: { characterId, from, to, expectedMinDuration, actualDuration, supportingEvent? }[] }"
---

# 旅行时长校验（check_location_travel）

## 任务

按 R-LOCATION-TRAVEL-01 检测角色 A→B 的转移是否符合 world 中声明的合理时长。

## 检测步骤

```
1. 按 (character, storyTime asc) 排序场景出场：scenes_per_char[c] = [(sceneId, storyTime, location)]
2. 对每个 character，遍历相邻场景 (s_prev, s_curr)：
   if s_prev.location != s_curr.location:
       gap = s_curr.storyTime - s_prev.storyTime
       # 找 places[A].connections 中 to=B 的所有可行 mode
       paths = compute_min_travel(worldSetting.places, s_prev.location, s_curr.location)
       if paths.empty:
           # 无直接 / 间接路径
           if worldSetting.specialRules allows magic_portal / teleport in this range:
               continue
           emit critical issue with "无可达路径" evidence
       elif gap < min(paths.duration):
           # 找两场景之间是否有 location_travel 事件 + 显式加速描写
           if not (location_travel event with mode allowed AND actualDuration ≥ 0.5 * min(paths.duration)):
               emit critical issue with expected vs actual
       elif location_travel event present:
           # 校验 event.duration 与 connection.duration 容差 ±20%
           if abs(event.duration - matched.duration) / matched.duration > 0.2:
               emit must issue "旅行事件时长与世界设定不一致"
```

## 行为约束

- 严重级 critical / must（依触发分支）；
- evidence 包含 from / to / expectedMinDuration / actualDuration / 引用的 connection 或 specialRule；
- 不修改输入；
- 当 `worldSetting.places[].connections` 全部缺失时降级，仅返回 1 条 info issue「世界缺少 connections 声明，本规则降级」。

## 失败处理

- scenes 为空：返回空 issues；
- 同一场景 location 缺失：跳过该场景对并附 info issue。
