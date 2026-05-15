# 角色（Character）

> 一个角色文件 = 一个独立的 JSON。每个角色都是 `core`（必备核心）+ `modules`（按启用扩展挂载）。

---

## 一、这个文件长什么样

- **位置**：`<projectRoot>/bible/characters/<characterId>.json`
- **schema**：[`spec/schemas/Character.schema.json`](../../spec/schemas/Character.schema.json)
- **命名**：`ch-<3 位数字>`，如 `ch-001` / `ch-002`
- **参考实例**：[`examples/short-story-001/bible/characters/ch-001.json`](../../examples/short-story-001/bible/characters/ch-001.json)
- **谁写**：`CharacterDesigner`
- **谁读**：所有写作 / 校验 Agent；`CharacterVoicer` 用得最多

---

## 二、双层结构

```text
Character
├── core           ← 框架保证存在的字段（不可被扩展占用）
│   ├── roleInStory / gender / age / occupation
│   ├── shortDescription / values
│   ├── goals[]   ← Goal.schema.json
│   ├── wealthLevel / socialStatus
│   ├── emotionalState
│   └── status    ← alive / dead / missing / retired / incapacitated
└── modules        ← 扩展按 hook 挂载，互不污染
    ├── background       ← character-background-*
    ├── personality      ← character-personality-*（bigfive / mbti 并列）
    ├── appearance       ← character-appearance-*
    ├── speech           ← character-speech-*
    ├── arc              ← character-arc-*
    └── trajectory       ← character-trajectory-*
```

**只有** `core` 是框架硬性要求的；`modules.*` 是不是必须，取决于 `project.json.enabledExtensions` 里启用了哪些。

---

## 三、用 AI 操作

### 3.1 新建一个角色

```text
请按 spec/agents/character-designer.md 担任 CharacterDesigner。
新建 bible/characters/ch-001.json：
- 名字: 林晓
- 性别: female
- 年龄: 18 (teen)
- roleInStory: protagonist
- 短描述: 习惯观察、有写日记习惯的女生
- 目标: 1) 考上外地大学 2) 把高三最后认真记下来
- 启用了 background.standard / personality.bigfive / personality.mbti / appearance / speech / arc.three-stage / trajectory.branches
请把对应 modules.* 都填好。MBTI 选 INFP。
完成后用 schema 自检。
```

### 3.2 修改性格 / 弧线

```text
ch-001 的 arc 当前 fromState 太冷淡。请改为：
- fromState: 一个安静、向内、把目光放在远处的女生
- 第一个 turningPoint 改在 2024-05-18（借伞那天）
保持 toState 不变。改完只输出 patch 后的 modules.arc。
```

### 3.3 角色死亡 / 退场（长篇相关）

```text
ch-007 在第 12 章意外车祸死亡。请：
1. 把 ch-007.json 的 core.status 改为 "dead"
2. 在 state/events.jsonl 追加 character_exit 事件，consequences 包含 status set 操作
3. 提醒我：R-DEATH-PERMANENCE-01 之后不允许 ch-007 再以现实形式出现（梦境 / 闪回除外）
```

### 3.4 从大纲倒推角色目标

```text
看 bible/outline.json 的 ending.characterEndStates。
ch-001 结局是 "依然安静但开始愿意被记住"。
请反推：ch-001 在故事开始时应该有什么目标，故事中应该经过什么 turningPoint 才合理。
把结果改写进 ch-001.json 的 core.goals 与 modules.arc。
```

---

## 四、手动编辑

### 4.1 `core` 必填字段

```jsonc
{
  "id": "ch-001",                            // ★ 必须 ch- 前缀，不可改
  "projectId": "my-first-novel",
  "name": "林晓",
  "aliases": ["晓晓"],                        // ≤ 8 个；命名一致性会读
  "core": {
    "roleInStory": "protagonist",            // protagonist / deuteragonist / antagonist / foil / mentor / supporter / minor / narrator
    "gender": "female",
    "age": { "value": 18, "stage": "teen" }, // 或 range: [16, 20]
    "occupation": "高三学生",
    "shortDescription": "一句话标签式描述。",
    "values": ["真诚", "独立"],
    "goals": [
      {
        "id": "goal-001-college",
        "description": "考上一所外地的大学。",
        "type": "self",                       // self / family / community / ideological / material
        "subType": "自我实现",
        "priority": 0.8,                       // 0-1
        "status": "active",                    // active / achieved / abandoned / transformed / failed
        "originStoryTime": "2023-09",
        "drivers": ["想见见更大的世界"],
        "obstacles": ["数学不稳定"]
      }
    ],
    "wealthLevel": 35,                         // 0-100，影响举止描写
    "socialStatus": 40,
    "emotionalState": {
      "mood": "克制的期待",
      "stress": 0.55, "energy": 0.6,
      "note": "临近高考，但比身边大多数同学略平静一些。"
    },
    "status": "alive"                          // 默认；L2 长篇受 R-DEATH-PERMANENCE-01 约束
  },
  "createdAt": "2026-05-10T11:00:00Z",
  "tags": ["主角", "INFP"]
}
```

> `goals[].priority` 是会变的。事件 `goal_status_change` 可以改 `status` 或 `priority`。

### 4.2 `modules.*` 怎么填

模板里**已实现**的角色模块扩展见 `extensions/character-*`。每个扩展自己定义自己挂的子结构。常用：

- **background.standard**：`birthplace` / `family` / `education[]` / `formativeEvents[]` / `economicHistory[]`
- **personality.bigfive**：5 维 0-1 + `dominantTraits[]` + `localTraits{}`
- **personality.mbti**：`type` + `cognitiveFunctions[]` + `tendencies[]`
- **appearance**：`face / body / aura[] / dressing / signature[]`
- **speech**：`registerLevel` / `dialect` / `catchphrases[]` / `preferredWords[]` / `avoidWords[]` / `rhetoric[]` / `dialogueLength` / `humorStyle`
- **arc.three-stage**：`theme` / `shape` / `fromState` / `toState` / `turningPoints[]`
- **trajectory.branches**：`mainLine` + 多条 `branches[]`（用于结局倒推 / 中途变结局）

具体字段去 `extensions/<id>/EXTENSION.md` 看。**写不准时直接看 [`examples/short-story-001/bible/characters/ch-001.json`](../../examples/short-story-001/bible/characters/ch-001.json) 复制结构**。

### 4.3 `memoryRefs[]`（运行时自动写）

```jsonc
{
  "eventId": "00000000-0000-4000-8000-000000000005",
  "storyTime": "2024-05-17T17:00:00",
  "subjectiveInterpretation": "陈舟原来不是那么冷的人。",
  "salience": 0.7,
  "emotionalCharge": 0.5
}
```

这是 `Character Voicer` 在 scene 落盘时**自动追加**的，**你不要手填**，除非要追加一条历史性记忆。

---

## 五、可演化字段（事件触发）

| 字段 | 事件 kind |
|---|---|
| `core.emotionalState` | `scene_confirmed`（merge）/ `chapter_confirmed` |
| `core.wealthLevel` | `wealth_level_change` |
| `core.socialStatus` | `social_status_change` |
| `core.goals[].status` / `priority` | `goal_status_change` |
| `core.status` | `character_exit` / `character_introduced` |
| `core.values` | 慎改；改请走 `bible_revision` |
| `modules.arc.fromState/toState/turningPoints` | `bible_revision` |
| `memoryRefs` | 任意 scene_confirmed（自动） |

---

## 六、增 / 删 / 改 角色的正确姿势

- **新增**：`ch-NNN.json` 新建文件即可。同步在 `bible/relationships.json` 里建立与既有角色的关系。
- **删除**：极度不建议直接删文件。如果是故事内退场，加 `character_exit` 事件；如果是 Bible 期就要砍人，请走 `bible_revision` 事件并归档原文件到 `bible/.history/`。
- **改名**：`name` / `aliases` 自由改；`id` **绝对不能改**，否则破坏 events 历史。

---

## 七、常见坑

- **没启用某模块却写了 `modules.<那个>`**：Orchestrator 在 `strictExtensions=true` 时会拒。先在 `project.json.enabledExtensions` 里加再写。
- **`goals[].id` 与 `arc.turningPoints[].id` 重复**：必须各自唯一。
- **同时启用 bigfive + mbti**：完全允许，两者并列存在 `modules.personality.bigfive` / `modules.personality.mbti`。AI 会综合两套画像作戏。
- **`R-AGE-01` 行为风格匹配年龄阶段**：18 岁角色却讲 60 岁老人才有的话，会被打。`age.stage` 是诊断锚点，认真填。
- **`R-VOICE-01` 角色台词与声音一致性**：`modules.speech.catchphrases` / `avoidWords` / `preferredWords` 是 voicer 的硬约束，请认真给。

---

## 下一步

- 改完角色 → 去 [`relationships.md`](relationships.md) 配关系
- 想自动批量补齐多个角色 → 翻 [`../reference/ai-prompts-cookbook.md`](../reference/ai-prompts-cookbook.md)
