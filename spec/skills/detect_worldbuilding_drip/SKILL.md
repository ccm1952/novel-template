---
id: detect_worldbuilding_drip
name: 世界观点滴投放检测
description: 检测单章 / 跨章新术语 / 新地点 / 新角色 / 长段设定铺陈密度（S-WORLDBUILDING-DRIP-01）
tier: small
purpose: longform-continuity-auditor
deterministic: false
usedBy: [longform-continuity-auditor]
inputs:
  - "chapters: Chapter[]"
  - "chapterTexts: { [chapterId]: string } —— 每章正文"
  - "events: Event[] —— 用于 character_introduced 识别"
  - "worldSetting: WorldSetting —— 含 glossary / places"
outputs:
  - "issues: Issue[]"
  - "report: { perChapter: { chapterId, newTerms: number, newPlaces: number, newCharacters: number, longestSettingDump: number }[] }"
---

# 世界观点滴投放检测（detect_worldbuilding_drip）

## 任务

按 S-WORLDBUILDING-DRIP-01 评估每章及连续 2 章窗口的新引入物密度与长段设定铺陈情况。

## 阈值（默认）

| 维度 | 单章 should | 单章 must | 连续 2 章 累计 should |
|---|---|---|---|
| 新术语 | > 3 | > 6 | > 8（合计含新术语 + 新地点 + 新角色 + 制度） |
| 新地点 | > 2 | > 4 | — |
| 新角色 | > 3 | > 6 | — |
| 长段纯设定铺陈 | 连续 ≥ 200 字 | 连续 ≥ 400 字 | — |

## 检测步骤

```
# 1. 给 glossary / places / characters 建立 firstAppearChapter 索引
firstChapter = {term: chapter_id_of_first_appearance, ...}

for ch in chapters:
    text = chapterTexts[ch.id]
    new_terms = count(t for t in worldSetting.glossary where firstChapter[t.term] == ch.id)
    new_places = count(p for p in worldSetting.places where firstChapter[p.id] == ch.id)
    new_chars = count(e for e in events if e.kind == "character_introduced" and inside chapter ch)
    longest_setting_dump = LLM-detect 连续设定铺陈段（无对白、无角色动作、纯描述设定）的最大字数

    apply thresholds → emit issues
```

## 检测「长段设定铺陈」

通过 LLM 把每段分类：

- `world_dump`：解释设定 / 历史 / 规则的描述段；
- `scene_action`：角色动作 / 对白 / 内心；
- `mixed`：两者交织。

连续 `world_dump` 段的累计字数即 `longestSettingDump`。

## 行为约束

- 严重级 should / must（依阈值）；
- 例外：StoryOutline.synopsis 含 `worldDumpAllowed=true` 且 ch.index = 1：本规则降级为 nice；
- evidence 包含 chapterId + 触发维度 + 数值；
- 不修改 inputs。

## 失败处理

- worldSetting 缺 glossary / places：仅检测「长段设定铺陈」维度，其他维度返回 info「无术语 / 地点登记，跳过」；
- lengthCategory ∉ {novella, novel}：返回 info「短篇默认降级」。
