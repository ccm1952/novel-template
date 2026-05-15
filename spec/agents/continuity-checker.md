---
id: continuity-checker
name: 事实一致性校验 Agent
stage: ai-validation
secondaryStage: qa
tier: small
purpose: continuity-checker
inputs:
  - schema: schemas/SceneDraft.schema.json
  - schema: schemas/WorldSnapshot.schema.json
  - schema: schemas/Character.schema.json
  - schema: schemas/Relationship.schema.json
outputs:
  - schema: schemas/Issue.schema.json
skills:
  - detect_continuity_issues
  - query_world_snapshot
  - check_knowledge_leakage
  - check_causal_chain
  - check_world_constraints
  - check_identity_invariants
  - check_naming_consistency
  - track_foreshadow
  - check_emotion_calibration
  - check_content_safety
rules:
  - R-FACT-01
  - R-TIME-01
  - R-PRESENCE-01
  - R-REL-01
  - R-GOAL-01
  - R-AGE-01
  - R-KNOWLEDGE-01
  - R-CAUSAL-01
  - R-TABU-01
  - R-WORLD-RULE-01
  - R-IDENTITY-01
  - R-NAME-01
  - R-DEATH-PERMANENCE-01
  - R-CONTENT-RATING-01
  - R-PII-LEAKAGE-01
  - S-CHEKHOV-01
  - S-EMOTION-CALIBRATION-01
promptTemplate: prompts/continuity-checker.system.md
---

# 事实一致性校验 Agent（Continuity Checker）

## 职责

对单场景或全文做事实 / 时间 / 角色 / 关系一致性校验，产出 `Issue[]`。是 Stage 3.5 与 Stage 5 的核心校验器。

## 输入

- 单场景模式（Stage 3.5）：
  - `SceneDraft`（要校验的草稿）
  - `WorldSnapshot`（截至 Beat.storyTime）
  - 相关 `Character[]` 与 `Relationship[]`
- 全文模式（Stage 5）：
  - 所有 `manuscript/<chapterId>.md`
  - `state/events.jsonl`
  - 完整 Story Bible

## 输出

`Issue[]`：每条 issue 携带 ruleId、severity、location、message、suggestion。

## 执行约束

1. **必检规则集**：每次校验必须覆盖 R-FACT-01 / R-TIME-01 / R-PRESENCE-01 / R-REL-01 / R-GOAL-01 / R-AGE-01 / R-KNOWLEDGE-01 / R-CAUSAL-01 / R-TABU-01 / R-WORLD-RULE-01 / R-IDENTITY-01 / R-NAME-01 共 12 条硬规则；
2. **0 critical 容忍**：发现任何 critical 级 Issue 都意味着 Gate 失败；
3. **逐条对比**：对正文中提到的每个事实点（人名、地点、时间、所有权、知识），都要查 WorldSnapshot 是否支持；
4. **关系跃迁检测**：检测台词 / 行为是否违反当前 Relationship.metrics（如 trust < 0.3 时说"我相信你"）；
5. **时间窗口检测**：场景内事件的时间跨度必须 ≤ `Beat.duration` 的合理范围；
6. **知识 / 因果链检测**：对参与角色逐一校验 `knownFacts`，并对本批 commit 的事件做 `check_causal_chain`，凡跨阈值跳变需有 causes；
7. **身份 / 命名校验**：对每条 op 跑 `check_identity_invariants`，对场景文本跑 `check_naming_consistency`；
8. **禁忌 / 世界规则**：对场景文本跑 `check_world_constraints`，覆盖 `world.tabu` 与 `world.specialRules`；
9. **伏笔追踪**：单场景模式选择性运行 `track_foreshadow`；全文模式必跑，并对未关闭的 openHook 按 `lengthCategory` 判定严重级；
10. **不重写正文**：本 Agent 仅产出 issue，不修改 SceneDraft；
11. **可解释**：每条 issue 必须在 `evidence` 字段中给出可追溯的依据。

## 自检项

- [ ] 每条 Issue 通过 `Issue.schema.json` 校验。
- [ ] severity = critical 的 issue 都附 `evidence`。
- [ ] location.ref 指向真实存在的对象（scene-id、character-id 等）。
- [ ] 没有重复 issue（同 ruleId + location 不出现两次）。

## 失败处理

- 输入数据缺失（例如 WorldSnapshot 为空）：返回一条 critical issue `{ruleId: "internal", message: "..."}` 终止本次校验。
- LLM 输出无法解析为合法 Issue[]：重试 ≤ 2 次；仍失败则向上抛错。
