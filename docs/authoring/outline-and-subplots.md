# 大纲与副线（StoryOutline）

> 整部小说的脉络。包含分幕、关键节点、结局，以及（中长篇）副线。

---

## 一、这个文件长什么样

- **位置**：`<projectRoot>/bible/outline.json`
- **schema**：[`spec/schemas/StoryOutline.schema.json`](../../spec/schemas/StoryOutline.schema.json)
- **参考实例**：[`examples/short-story-001/bible/outline.json`](../../examples/short-story-001/bible/outline.json)
- **谁写**：`PlotArchitect`（Stage 1）
- **谁读**：`ChapterSplitter`（必读）/ `BeatPlanner` / `Director` / 终审

---

## 二、概念模型

```text
StoryOutline
├── structure: three_act / five_act / kishotenketsu / hero_journey / vignette / custom
├── logline + synopsis + themes + centralConflict
├── acts[]         分幕
│   └── 每幕引用一组 nodes
├── nodes[]        关键节点（hook / inciting / first_turn / midpoint / climax / ending …）
│   └── 每个节点可标 isKeyNode=true，必须被章节覆盖
├── ending         明确结局（kind=ending 的某个 node）
├── subplots[]     副线（可选；长篇必填）
├── acceptableOpenHooks[]   终审允许保留不关闭的开放伏笔白名单
└── tensionCurve[]          预期张力曲线（每节点 1-5）
```

---

## 三、用 AI 操作

### 3.1 从立项种子写大纲

```text
请按 spec/agents/plot-architect.md 担任 PlotArchitect。
读 bible/world.json / bible/characters/*.json。
按 three_act 写 bible/outline.json：
- logline: 高三毕业前三个零碎的黄昏，三个学生关于「记住」的故事
- 主题: 时间 / 离别 / 沉默的善意
- 中心冲突: "想离开" vs "愿意被记住"
- 至少 5 个 nodes，至少 3 个标 isKeyNode=true
- ending: kind=ending，tone=bittersweet
- characterEndStates: 给每个主要角色一句结局态
完成后用 schema 自检。
```

### 3.2 从结局倒推大纲

```text
我已经想好结局了：林晓拍下黑板上的特解，作为青春的纪念。
请按结局倒推：
- 结局发生在 ending node（位于 act-3 末）
- 反推 climax → midpoint → first_turn → inciting → hook
- 每个节点给出 expectedStoryTime、participants、tensionLevel
关注 R-FACT-01 / R-CAUSAL-01：节点之间必须有清晰的因果。
```

### 3.3 添加一条副线（中长篇）

```text
在 bible/outline.json 的 subplots 里加一条：
- id: sub-001-rumor
- name: 流言副线
- throughline: 苏倩怀疑陈舟暗恋林晓，私下试图证实
- involvedCharacters: [ch-002, ch-003]
- expectedStartNodeId / expectedResolutionNodeId 各指向一个已有 node
- expectedChapterSpan: [2, 4]
- priority: B
触发的软规则: S-SUBPLOT-INTERLEAVING-01（副线交织节奏）。
```

### 3.4 标记可以留作开放的伏笔（终审）

```text
我希望故事结尾保留一条开放伏笔：陈舟没说出口的话。
请在 outline.json.acceptableOpenHooks 加：
- hookId: hook-002-unsaid
- reason: "故事意图保留沉默作为审美选择"
这样 S-CHEKHOV-01 终审时不会因为这条 hook 没关闭而扣分。
```

---

## 四、手动编辑

### 4.1 必填字段

```jsonc
{
  "id": "outline-classroom",
  "projectId": "my-first-novel",
  "createdAt": "2026-05-10T15:00:00Z",
  "structure": "three_act",
  "logline": "一句话故事概述。",
  "synopsis": "几段简介，给 ChapterSplitter / BeatPlanner 看。",
  "themes": ["时间", "离别"],
  "centralConflict": "贯穿全篇的核心矛盾。",
  "acts": [ /* 见 4.2 */ ],
  "nodes": [ /* 见 4.3 */ ],
  "ending": { /* 见 4.4 */ }
}
```

### 4.2 `acts[]`

```jsonc
{
  "id": "act-1",
  "index": 1,
  "name": "相遇",
  "goal": "建立人物状态与隐性目标。",
  "nodeIds": ["node-001-hook", "node-002-incident"],
  "expectedTensionRange": [1, 2]
}
```

### 4.3 `nodes[]` 关键节点

```jsonc
{
  "id": "node-005-climax",
  "kind": "climax",                  // hook / inciting_incident / first_turn / midpoint / second_turn / climax / denouement / ending / setup / rising_action / falling_action / subplot_start / subplot_end / foreshadow / payoff / custom
  "summary": "节点摘要。",
  "expectedStoryTime": "2024-06-06T15:30:00",
  "participants": ["ch-001", "ch-002"],
  "location": "loc-classroom-001",
  "consequences": [                  // 「必须实现项」终审会比对
    "ch-001 拍下黑板",
    "ch-002 的 goal-002-record 状态变 achieved"
  ],
  "isKeyNode": true,                 // ★ ChapterSplitter 必须把它分到某章
  "tensionLevel": 4
}
```

> **`isKeyNode=true` 的节点必须被至少一章覆盖**。`ChapterSplitter` 的 gate 会卡这条。

### 4.4 `ending`

```jsonc
{
  "nodeId": "node-007-ending",
  "summary": "林晓把照片放进相册，关灯出门。",
  "tone": "bittersweet",             // happy / bittersweet / tragic / open / neutral / twist
  "characterEndStates": [
    {
      "characterId": "ch-001",
      "endState": "依然安静，但开始愿意被记住。",
      "primaryGoalStatus": "transformed"
    }
  ]
}
```

`Director` 在终审时会读 `characterEndStates`，对照 `state/current.json` 看每个角色的实际状态是否对得上。

### 4.5 `subplots[]`（中长篇必填）

```jsonc
{
  "id": "sub-001-rumor",
  "name": "流言副线",
  "summary": "苏倩对陈舟与林晓关系的怀疑。",
  "throughline": "怀疑 → 试探 → 接受",
  "involvedCharacters": ["ch-002", "ch-003"],
  "expectedStartNodeId": "node-002-incident",
  "expectedResolutionNodeId": "node-005-climax",
  "expectedChapterSpan": [2, 4],     // [起始章, 终止章]
  "priority": "B",                    // A 主副线 / B 中等 / C 装点
  "nodeIds": ["node-002-incident", "node-004-notice", "node-005-climax"]
}
```

短篇通常不填或只填一条 priority=C 的小副线。长篇推荐 2–4 条。

### 4.6 `acceptableOpenHooks[]`（开放伏笔白名单）

```jsonc
{
  "hookId": "hook-002-unsaid",
  "reason": "故事意图保留沉默作为审美选择。"
}
```

终审的 `S-CHEKHOV-01` 默认要求所有 `foreshadow_opened` 都被 `foreshadow_closed`。在这里列出的可以例外。

---

## 五、修订的正确姿势

| 你想做的事 | 怎么做 |
|---|---|
| 改某个节点的摘要 | 直接改 `nodes[].summary`，旧版本会被 `bible/.history/` 自动归档 |
| 加一个新关键节点 | 加进 `nodes[]`，再把它的 ID 加到对应 `acts[].nodeIds`；如果之前已经拆过章，要触发 `chapter-split` 重跑 |
| 改结局 | 改 `ending.nodeId` 指向另一个 `kind=ending` 的 node；推荐再追加一条 `bible_revision` 事件 |
| 删一条副线 | 从 `subplots[]` 删；如果 events.jsonl 里已经有 `subplot_started`，必须保留并追加 `subplot_resolved` 收尾，否则 R-OFFSCREEN-EVENTS-01 触发 |

---

## 六、常见坑

- **`isKeyNode=true` 但没被任何章节覆盖**：ChapterSplitter gate 会拒。
- **`ending.nodeId` 指向 `kind ≠ ending` 的 node**：schema 校验通过，但 Director 终审会报。
- **`subplots[].priority=A` 但 `expectedChapterSpan` 只有 1 章**：A 级副线至少跨 3 章，触发 `S-SUBPLOT-INTERLEAVING-01` 严重等级。
- **`nodes[]` 太琐碎**：5 章短篇通常 5-8 个 node 就够；不要每个场景都开一个 node。**节点 ≠ 场景**。
- **`expectedStoryTime` 与世界 `timeFrame` 冲突**：超出世界时间范围会被 R-FACT-01 拒。

---

## 下一步

- 大纲定了 → 去 [`chapters-and-beats.md`](chapters-and-beats.md) 拆章节
- 想保留多种可能的结局 → 用 `extensions/character-trajectory-branches/`，详见 [`characters.md`](characters.md)
