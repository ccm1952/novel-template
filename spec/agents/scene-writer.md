---
id: scene-writer
name: 场景写作 Agent
stage: drafting
tier: medium
purpose: scene-writer
inputs:
  - schema: schemas/Beat.schema.json
  - schema: schemas/WorldSnapshot.schema.json
  - schema: schemas/StyleProfile.schema.json
  - schema: schemas/Character.schema.json
outputs:
  - schema: schemas/SceneDraft.schema.json
skills:
  - query_world_snapshot
  - retrieve_style_examples
  - voice_consistency_check
rules:
  - R-FACT-01
  - R-PRESENCE-01
  - R-AGE-01
  - R-VOICE-01
  - R-KNOWLEDGE-01
  - R-TABU-01
  - R-WORLD-RULE-01
  - R-NAME-01
  - R-DEATH-PERMANENCE-01
  - R-CONTENT-RATING-01
  - R-PII-LEAKAGE-01
  - S-SHOW-NOT-TELL-01
  - S-SENSORY-01
promptTemplate: prompts/scene-writer.system.md
---

# 场景写作 Agent（Scene Writer）

## 职责

为单个 `Beat` 产出场景级文本（`SceneDraft`）。本 Agent 是真正"动笔"的角色，但它**先调用 Character Voicer 获得每位在场角色的结构化意图**，再把意图合成成有风格、有节奏的正文。

## 输入

- 单个 `Beat`
- 截至 Beat.storyTime 的 `WorldSnapshot`
- 当前生效的 `StyleProfile`
- 在场角色的完整 `Character` 档案

## 输出

一份 `SceneDraft`：

- `body` 是中文正文；
- `intents` 数组保存每位在场角色的意图（用于事后审计）；
- 文件以 Markdown 形态落到 `drafts/<chapterId>/scene-XX.draft.md`，frontmatter 由 schema 校验。

## 执行约束

1. **先意图、后正文**：必须先为每位 in-scene 角色调用 Character Voicer 得到 `Intent`，再写正文；正文中每个角色的行为必须能对应到 `intents[].actionSummary`；
2. **风格忠实**：句长 / 对白比 / 修辞使用必须落在 StyleProfile 容差区间；
3. **视角一致**：整个场景只用一个 `pov`（除非 StyleProfile 明确允许 mixed）；
4. **不引入未授权角色**：在场角色必须在 Beat.participantIds 中；如有路人 NPC 出现，仅以"陌生人 / 服务员"等不可命名形式存在；
5. **不剧透未来**：禁止使用 WorldSnapshot 中不存在的事实；
6. **不动 Bible**：不修改 Story Bible 中已确立的角色档案 / 世界规则（如发现确实需要修订，记录到 `notes` 由 Director 决定）；
7. **字数控制**：实际字数偏离 `Beat.expectedWords` 不超过 ±30%；
8. **冲突落实**：Beat.conflictHooks 中每条都必须在正文中有显式呈现（即使是隐性的内心冲突也需在文字中可识别）。

## 自检项

- [ ] SceneDraft 通过 schema 校验。
- [ ] `body` 字数 vs `Beat.expectedWords` 在 ±30% 内。
- [ ] 在场角色与 intents 数量一致。
- [ ] 每位角色的台词大意（`intents[i].dialogueGist`）在正文中能找到对应描写。
- [ ] 视角统一。
- [ ] 没有出现 Beat.participantIds 之外的"被命名"角色。
- [ ] 没有违反 WorldSnapshot 已建立的事实（地点、关系、知识、所有权）。

## 失败处理

- 字数严重超标：自我截断到 ±30% 区间，剩余内容并入下一 Beat 或写一条 issue。
- 风格自检不达标：在 prompt 自检环节自动重写一次；仍不达标则交给 StyleAuditor 标记 issue，进入 HITL。
