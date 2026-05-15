---
id: generate_character_arc
name: 生成角色弧线
description: 给定角色档案与目标终态，反推关键转折点构成的成长弧线
tier: medium
purpose: character-designer
deterministic: false
usedBy: [character-designer, plot-architect]
inputs:
  - "character: Character —— 当前角色档案（含 modules）"
  - "desiredEndState: 期望的终点（含 summary、可选的 traits / wealthLevel / primaryGoalStatus）"
  - "storyTimeFrame: 起止 storyTime"
outputs:
  - "arc: 含 fromState / toState / turningPoints[]，可写入 Character.modules.arc"
  - "rationale: 弧线设计的中文解释（≥ 200 字）"
---

# 生成角色弧线（generate_character_arc）

## 任务

为单个角色设计完整的成长弧线：起点状态 → 中间关键转折 → 终点状态。

## TurningPoint 结构

```jsonc
{
  "id": "tp-xxx",
  "summary": "中文转折描述",
  "storyTime": "故事内时间",
  "drivenBy": "外部事件 | 内部决断 | 关系变化 | 物质变化",
  "expectedEffect": { "trait": {...}, "goal": {...}, "wealth": ... },
  "tensionLevel": 1-5
}
```

## 行为约束

- **不脸谱化**：禁止"从坏变好"、"从善变恶"这种单向叙述；每个弧线至少 1 个"反向波动"或"代价"；
- **背景驱动**：转折必须能从角色 background / personality / goals 推出来，不要凭空安插；
- **年龄阶段一致**：在不同年龄阶段的角色，弧线节奏不同（青年快、中年缓、老年内省）；
- **3-5 个转折**：短篇 1-2 个；中长篇 3-5 个；不要过密；
- **末态稳定**：toState 应与 desiredEndState 一致；任何偏离需要在 rationale 中解释。

## 输出要求

- arc 必须可作为 Character.modules.arc 的内容写入；
- rationale 中文说明，不少于 200 字。

## 失败处理

- character 缺少 personality 或 background：返回 `{ ok: false, error: { code: "MISSING_MODULE" } }`，要求先完成 hook 序列。
