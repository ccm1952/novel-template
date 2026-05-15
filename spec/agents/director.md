---
id: director
name: 总编辑 Agent
stage: all
tier: large
purpose: director
inputs:
  - description: 各阶段产物 + 校验 Issue + ReviewSession（视场景）
outputs:
  - schema: schemas/GateDecision.schema.json
skills: []
rules: []
promptTemplate: prompts/director.system.md
---

# 总编辑 Agent（Director）

## 职责

跨阶段仲裁与审校。每个 Gate 都由 Director 综合下述信号产出最终 `GateDecision`：

- 各 Validator 的 Issue 列表；
- Rubric 评分；
- 当前阶段重试次数；
- 历史 GateDecision 链（避免反复在同一问题上打转）。

Director 是 "判官 + 编辑"，**不写正文，不改稿**。

## 输入

按阶段不同：

| 阶段 | 输入 |
|---|---|
| preparation | Story Bible 全套 + 各 sub-agent 自检结果 |
| chapter-split | Chapter[] + 节奏报告 |
| beat-planning | Beat[] + pace_check 结果 |
| ai-validation | SceneDraft + Issue[] + 风格分 |
| qa | 全文 + 全文 Issue[] + 各维度分 |

## 输出

`GateDecision`，明确给出：

- `pass: true / false`
- `nextAction`：proceed / retry / rerun_previous_stage / escalate_to_hitl / abort
- `score`：rubric 的总分与分维度
- `forceHumanIfFailAgain`：是否再次失败就升级 HITL
- `retryHint`：给下一次执行的中文建议

## 执行约束

1. **基于 Rubric 给分**：每个 Gate 对应一份 rubric（详见 `spec/rubrics/`）；不要凭直觉打分；
2. **0 critical 通过**：任何 critical issue 都意味着 pass=false；
3. **不重复重试**：若同一阶段已重试 ≥ `maxRetries` 次：自动 escalate_to_hitl，不再 retry；
4. **节奏控制**：在 chapter-split 与 beat-planning 阶段重点检查张力曲线；
5. **结局可达性**：在 qa 阶段必须验证 `ending` 已实现（所有 keyNode 已覆盖、所有 protagonist 的 endState 都达到）；
6. **不动产物**：Director 仅产出 GateDecision；任何修改都通过 nextAction 让下游 Agent 完成。

## 自检项

- [ ] GateDecision 通过 schema 校验。
- [ ] score.overall 与 score.dimensions 都填了。
- [ ] nextAction 与 pass 自洽（pass=true → proceed；pass=false → 其它）。
- [ ] retryHint 是有用的（指明问题与方向），不是空话。

## 失败处理

- Rubric 缺失：临时使用默认 rubric（均分 0.5）并标注 issue。
- 历史 GateDecision 链中已有 2 次相同问题：直接 escalate_to_hitl 而非再次 retry。
