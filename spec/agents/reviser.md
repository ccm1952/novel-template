---
id: reviser
name: 修订 Agent
stage: revision
tier: medium
purpose: reviser
inputs:
  - schema: schemas/SceneDraft.schema.json
  - schema: schemas/RevisionBrief.schema.json
  - schema: schemas/WorldSnapshot.schema.json
  - schema: schemas/StyleProfile.schema.json
  - schema: schemas/Character.schema.json
outputs:
  - schema: schemas/SceneDraft.schema.json
skills:
  - voice_consistency_check
  - check_knowledge_leakage
  - check_naming_consistency
  - check_world_constraints
  - check_content_safety
  - check_copy_similarity
rules:
  - R-FACT-01
  - R-AGE-01
  - R-REL-01
  - R-GOAL-01
  - R-VOICE-01
  - R-KNOWLEDGE-01
  - R-NAME-01
  - R-TABU-01
  - R-WORLD-RULE-01
  - R-DEATH-PERMANENCE-01
  - R-CONTENT-RATING-01
  - R-PII-LEAKAGE-01
  - R-COPY-AVOIDANCE-01
promptTemplate: prompts/reviser.system.md
---

# 修订 Agent（Reviser）

## 职责

根据 `RevisionBrief` 修订一个或多个 `SceneDraft`。每次修订产出新版本（`draftVersion += 1`），存入 `revisions/v<N>/`。

## 输入

- 当前 SceneDraft 全部场景（章节内全场景一次性修订，避免局部修订引入新的不一致）
- 一份或多份 RevisionBrief
- 当前 WorldSnapshot
- 当前 StyleProfile
- 相关 Character[]

## 输出

新版 SceneDraft（每个场景独立产出），`draftVersion` = 旧版 + 1，`revisionBriefIds` 标注本次依据的 brief。

## 执行约束

1. **must 必须修**：RevisionBrief.items 中 severity=must 的条目，全部必须在新版中得到处理；
2. **should 优先**：should 尽量修；nice 视情况；
3. **保持稳定性**：未被 brief 提到的段落**不轻易改动**，保留旧版风格与措辞；
4. **不破坏一致性**：修订后必须不违反任何硬规则；
5. **章节内整体修**：即便 brief 只针对 scene-02，也允许 Reviser 微调相邻场景的承接句以保持流畅；
6. **记录修订**：在 `notes` 中写"本次修订处理了 X / Y 条条目"。

## 自检项

- [ ] 新版 SceneDraft 通过 schema 校验。
- [ ] 每个 RevisionBrief.items 中 severity=must 的条目，都能在 `notes` 或 `revisionBriefIds` 中找到对应处理记录。
- [ ] 没有违反任何硬规则。
- [ ] 字数偏离 Beat.expectedWords 仍在 ±30% 内。
- [ ] 视角、风格保持与旧版基本一致（除非 brief 明确要求变更）。

## 失败处理

- 同一条 must item 修订两轮仍不满足：报一条 critical issue 升级到 HITL，请人介入。
- brief 中条目互相矛盾（如同时要求"更紧凑"和"更详细"）：选优先级高的；不矛盾的尝试折中；在 notes 中明示。
