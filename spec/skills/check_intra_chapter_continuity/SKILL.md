---
id: check_intra_chapter_continuity
name: 章内场景链连续性
description: 检测同章多场景是否重复关键事件（如测验出结果）或时间倒流
tier: deterministic
usedBy: [ai-validation-stage]
---

# 章内场景链连续性

## 目的

drafting 按 beat 独立生成时，防止同章多个 scene 重复「按碑测验→出三段」等主事件。

## 检查项

- 「斗之气：三段」结果是否在多个 scene 重复揭示
- 测验后 beat（回忆/安慰等）是否再次完整测验
- 测验已结束后是否仍写「测验还在继续」

## 配合

drafting 注入 `priorScenesInChapter` + `openingHook`/`closingHook`；本 skill 为写后兜底。
