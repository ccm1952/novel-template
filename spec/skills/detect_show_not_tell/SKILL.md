---
id: detect_show_not_tell
name: 动作呈现 vs 直陈情绪检测
description: 评估场景中情绪呈现方式的分布，对应 S-SHOW-NOT-TELL-01
tier: small
purpose: style-auditor
deterministic: false
usedBy: [style-auditor]
inputs:
  - "text: string —— 场景正文"
  - "styleProfile: StyleProfile"
outputs:
  - "report: { showCount: number, tellCount: number, showRatio: number }"
  - "issues: Issue[]"
---

# 动作呈现 vs 直陈情绪检测（detect_show_not_tell）

## 任务

抽取场景中所有带情绪指向的句子并分类：

- **SHOW**：通过具体可观察的动作 / 表情 / 视线 / 呼吸 / 环境衬托情绪
  - 例：「她把笔尖抵在指节上敲了一下」
- **TELL**：直接命名情绪 / 内在状态
  - 例：「她非常紧张」「他感到很愤怒」「她心如刀绞」

## 阈值（默认）

- `showRatio = SHOW / (SHOW + TELL)`；
- showRatio ≥ 0.6 通过；
- showRatio < 0.6 且 tellCount > 4 触发 should；
- tellCount > 8 升级为 must；
- 任意 SHOW + TELL < 3：跳过本规则（场景情绪含量过低）。

## 检测流程

```
1. LLM 抽取所有「情绪指向句」及其分类（SHOW / TELL / NEUTRAL）；
2. 排除 NEUTRAL；
3. 排除「叙述者旁白说明世界规则」的句子；
4. 计算 showRatio；
5. 命中阈值则发 issue，evidence 给出代表性的 3-5 个 TELL 例句。
```

## 行为约束

- character_voicer 输出的纯内心独白 chunk 允许更高 TELL 比例（在 SceneWriter 渲染时仍受本规则约束）；
- 严重级：should（默认）；按上述阈值上调；
- evidence 中的代表性例句最多 5 条。

## 失败处理

- 文本过短或无情绪指向句：返回 info issue「样本不足」。
