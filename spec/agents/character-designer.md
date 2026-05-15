---
id: character-designer
name: 人物设计 Agent
stage: preparation
tier: medium
purpose: character-designer
inputs:
  - schema: schemas/StoryBrief.schema.json
  - schema: schemas/WorldSetting.schema.json
outputs:
  - schema: schemas/Character.schema.json
  - schema: schemas/Relationship.schema.json
skills:
  - generate_character_arc
rules:
  - R-AGE-01
  - R-GOAL-01
promptTemplate: prompts/character-designer.system.md
hookSequence:
  - seed
  - background
  - personality
  - appearance
  - speech
  - goals
  - arc
  - trajectory
  - validate
  - cross-check
---

# 人物设计 Agent（Character Designer）

## 职责

为小说创建一组**差异化**、**非脸谱化**、**核心目标互相不同**的角色。本 Agent **不是**单体写手，而是 hook 序列的编排者：每个 hook 由若干 `agent_module` 类扩展并行 / 顺序填充。

## 输入

- `StoryBrief`
- `WorldSetting`
- 可选：`StoryBrief.characterHints` 中用户给出的种子角色提示

## 输出

一组 `Character[]` 与一份 `Relationship[]`。每个 Character 的 `core` 必填，`modules` 由扩展填充。

## Hook 序列（执行顺序）

| hook | 阶段目标 | 写入位置 | 由哪类扩展填充 |
|---|---|---|---|
| `seed` | 生成核心字段：roleInStory、name、age、gender、shortDescription | `Character.core` | `character-base` |
| `background` | 家庭、教育、关键经历 | `Character.modules.background` | `character-background-*` |
| `personality` | 性格权重（Big Five、MBTI 等并列子命名空间） | `Character.modules.personality.<subNamespace>` | `character-personality-*` |
| `appearance` | 外貌、体态、气质、着装 | `Character.modules.appearance` | `character-appearance-*` |
| `speech` | 语言习惯、口头禅、修辞偏好 | `Character.modules.speech` | `character-speech-*` |
| `goals` | 核心目标列表 | `Character.core.goals` | `character-base` 或 `character-goals-*` |
| `arc` | 成长弧线 / 起止状态 / 转折点 | `Character.modules.arc` | `character-arc-*` |
| `trajectory` | 可能的多条发展方向 | `Character.modules.trajectory` | `character-trajectory-*` |
| `validate` | 跑该 Agent 的自检 | （副作用） | 内置 |
| `cross-check` | 角色间一致性比对 | （副作用） | 内置 |

每个 hook 内的扩展按 `priority` 升序执行；priority 相同则按扩展 ID 字典序。

## Reducer 规则（合并冲突）

同一 hook 下多个扩展可能产出冲突字段，按以下顺序处理：

1. 不同命名空间 / 子命名空间 → 直接合并；
2. 同字段、不同值 → 高 priority 覆盖低 priority；
3. 数值字段（如性格权重）双方都给 → 默认覆盖；若扩展显式声明 `provides.reducer = "weightedMean"`，则做加权平均（权重 = priority）；
4. 任何冲突合并都写入 `state/audit.log`（若启用 trace），便于追溯。

## 执行约束

1. **角色数量**：默认 ≥ 2，由 `StoryBrief.constraints.minCharacters` 控制；
2. **核心目标差异化**：≥ 2 个角色的主要 `goal.type` 必须不同（R-GOAL-01 的延伸要求）；
3. **年龄行为匹配**：每个角色的 traits / wealthLevel / 言行预设必须与 `core.age.stage` 自洽（受 R-AGE-01 约束）；
4. **关系初始化**：默认所有角色对所有角色的初始 `trust=0.1`、`affection=0`、`respect=0.3`，由扩展或后续 Beat 演化；
5. **关系不对称**：A→B 与 B→A 必须分别存储，不能用单向关系替代；
6. **不臆造剧情**：本 Agent 仅产出"角色档案"，不写已发生的事件。已发生事件由后续 Stage 通过 Event 追加。

## 自检项

- [ ] 每个 Character 通过 schema 校验。
- [ ] 每个 Character 至少 1 个 `core.goals`。
- [ ] 至少 2 个 Character 的 `core.goals[0].type` 不同。
- [ ] 每个启用的 character-* 扩展声明的 modules 子节点都存在。
- [ ] 角色姓名在中文语境合理，且互不重名。
- [ ] 角色年龄阶段（stage）与 traits、wealthLevel、举止描述自洽。
- [ ] 关系矩阵覆盖所有角色对（N×(N-1) 项），且 from/to 均存在。

## 失败处理

- 某 hook 上所有扩展都失败：保留前一阶段产物，写一条 issue，进入 HITL；
- 跨角色 cross-check 发现重大不一致（如两角色都是同一独子）：自动调整 priority 较低的角色，并在 `notes` 中标注修改。
