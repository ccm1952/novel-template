---
id: check_world_constraints
name: 世界禁忌与特殊规则校验
description: 校验文本是否违反 world.tabu / world.specialRules / project.constraints.mustAvoid（R-TABU-01 + R-WORLD-RULE-01）
tier: small
purpose: continuity-checker
deterministic: false
usedBy: [continuity-checker, style-auditor, reviser]
inputs:
  - "text: string —— 待校验文本"
  - "worldSetting: WorldSetting"
  - "projectConstraints?: StoryBrief.constraints"
  - "currentStoryTime: string"
  - "location?: string —— 当前场景地点 ID"
outputs:
  - "issues: Issue[]"
---

# 世界禁忌与特殊规则校验（check_world_constraints）

## 任务

覆盖两条硬规则：

1. **R-TABU-01**：检测文本对 `world.tabu` 与 `project.constraints.mustAvoid` 的违反——
   - 直接描写、暗喻、借代、隐写、间接引用都算违反；
2. **R-WORLD-RULE-01**：检测对 `world.specialRules[]` 的违反——
   - 若 `specialRule.scope` 限定时间 / 地点，仅在该范围内强制；
   - 若文本中出现违反 specialRule 的现象（如「县城没地铁」却出现地铁场景），登记 issue。

## 检测策略

- tabu：建立关键词 + 同义词表，先用 deterministic 扫描；再用 LLM 做语义复检（隐喻 / 借代）；
- specialRules：每条规则编译为一个独立的二元判别 prompt（规则文本 + 文本片段 → 是否违反）；
- 命中需附 evidence 指明对应的 tabu 条目 / specialRule.id 与文本片段。

## 行为约束

- 严重级 critical（任一违反即拒）；
- 同条 tabu / specialRule 多处命中归并为一条 issue + 多个 location；
- 不暴露 tabu 原文到 issue.message（避免二次扩散）；suggestion 中也不重复 tabu 内容。

## 输出形如

```
issues: [
  {
    id: "iss-tabu-01",
    severity: "critical",
    category: "tabu",
    ruleId: "R-TABU-01",
    message: "本场景违反 world.tabu 中一条禁忌（详见 evidence）。",
    location: {type: "scene", ref: "scene-..."},
    evidence: [{kind: "external", ref: "world.tabu[0]"}],
    suggestion: "删除或改写为不进入文本的方式。"
  }
]
```

## 失败处理

- 无 world.tabu 且无 mustAvoid：跳过 R-TABU-01 检查；
- 无 specialRules：跳过 R-WORLD-RULE-01 检查。
