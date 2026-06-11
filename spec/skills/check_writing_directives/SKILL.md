---
id: check_writing_directives
name: 写作指令与禁忌写后校验
description: 校验 SceneDraft.body 是否违反 must 级 writingDirectives / tabu / mustAvoid
tier: deterministic
usedBy: [ai-validation-stage, continuity-checker]
---

# 写作指令写后校验（check_writing_directives）

## 目的

双通道规则之**写后**支路：对 must 级约束做程序化检查。

## 覆盖

- `story-brief.constraints.mustAvoid`
- `world.tabu`
- `Chapter.writingDirectives`（severity=must）
  - 「禁止直接引语」→ 检测引号对白
  - 「必须包含 XXX」→ 子串匹配

## 配置

`project.json.runtime.validateWritingDirectives`（默认 `true`）。

写前注入见 `runtime.injectRulesPrompt`。
