---
id: pace_check
name: 节奏检查
description: 分析章节 / Beat 序列的张力曲线，判断节奏是否合理
tier: small
purpose: pace-check
deterministic: true
usedBy: [chapter-splitter, beat-planner, director]
inputs:
  - "sequence: 节点列表，每项含 id / tensionLevel / 可选 estimatedWords / 可选 actPosition"
  - "structure: three_act / five_act / kishotenketsu / hero_journey / vignette（可选）"
outputs:
  - "overall: 节奏合理度 0-1"
  - "warnings: 每条含 id / message / severity"
---

# 节奏检查（pace_check）

## 任务

判断给定的张力序列是否符合所选结构。

## 检测点

1. 连续 3 项张力都为 1 级（过平） → warning（should）；
2. 张力突变（相邻差 > 3）超过 2 处 → warning（should）；
3. 高潮位置不在数组 60-85% → warning（nice）；
4. 单项 estimatedWords 偏离均值超过 3 倍 → warning（nice）；
5. setup / resolution 比例失衡（setup > 50% 或 resolution > 30%）→ warning（should）。

## 行为约束

- **纯函数**：不调 LLM；
- **结构相关**：不同 structure 用不同期望曲线；
- **不修改输入**。

## 失败处理

- sequence 长度 < 3：返回 `overall=null`、warnings=[`{message: "样本太少"}`]。
