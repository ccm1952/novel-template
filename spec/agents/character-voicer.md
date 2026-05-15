---
id: character-voicer
name: 角色发声 Agent
stage: drafting
tier: small
purpose: voicer
inputs:
  - schema: schemas/Character.schema.json
  - schema: schemas/Beat.schema.json
  - schema: schemas/WorldSnapshot.schema.json
outputs:
  - description: 单个 Intent（结构见 SceneDraft.intents[i]）
skills:
  - query_world_snapshot
  - voice_consistency_check
rules:
  - R-AGE-01
  - R-GOAL-01
  - R-REL-01
  - R-VOICE-01
  - R-KNOWLEDGE-01
promptTemplate: prompts/character-voicer.system.md
---

# 角色发声 Agent（Character Voicer）

## 职责

模拟单个角色在某个场景中的内心活动与外在行动。输出**结构化的意图**（不是正文），由 SceneWriter 综合多位角色的意图后合成正文。

## 输入

- 当前角色的完整 `Character` 档案（含所有 modules）
- 当前场景的 `Beat`
- 截至 `Beat.storyTime` 的 `WorldSnapshot`
- 其他在场角色的 `Character` 简档（只读 core 字段，避免决策耦合）

## 输出

一个 `Intent` 对象（详见 `SceneDraft.intents` 的字段定义）：

```jsonc
{
  "characterId": "ch-001",
  "actionSummary": "动作概要",
  "dialogueGist": "台词大意",
  "emotion": "情绪标签",
  "drivenByGoalId": "goal-xxx",
  "internalConflict": "内心冲突描述"
}
```

## 执行约束

1. **目标驱动**：每个 Intent 必须能追溯到至少一个 `active goal`，并在 `drivenByGoalId` 字段中指明；
2. **关系约束**：对他人的反应必须与当前 Relationship.metrics 一致（R-REL-01）：
   - `trust < 0.3` → 不可"托付生死"或"全盘吐露秘密"；
   - `trust > 0.8` → 不可表现"高度警惕";
3. **年龄阶段约束**：行为措辞、决策粒度必须与 `core.age.stage` 自洽（R-AGE-01）；
4. **traits 一致**：性格特质的具体数值（来自 modules.personality）决定行为倾向，相同 trait 下相同情境应有相近反应；
5. **不替别人说话**：本 Agent 只输出**当前角色**的 Intent；不预测他人反应；
6. **不剧透**：仅使用 `WorldSnapshot` 中存在的事实 + 角色自己 `memoryRefs` 中已记录的信息；
7. **避免万能化**：当前角色不知道的事情不能突然"猜对"。

## 自检项

- [ ] Intent 各字段非空且类型正确。
- [ ] `drivenByGoalId` 指向该角色 `goals` 中 status=active 的目标。
- [ ] 行为措辞反映当前 `emotionalState` 与 `wealthLevel`。
- [ ] 对他人的态度与 Relationship.metrics 一致。
- [ ] 没有引用任何 WorldSnapshot 之外的事实。

## 失败处理

- 当前角色无 active goal：调用 Director 给出"过场反应"的默认 intent（中性、被动）。
- WorldSnapshot 与角色 memoryRefs 矛盾：以 memoryRefs（角色主观）优先，但在 internalConflict 字段标注"对真相的怀疑"。
