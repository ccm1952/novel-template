# 世界观（World）

> 决定故事在「哪里」「什么时代」「按什么规矩运行」。所有 Agent 都会读它，是事实底盘。

---

## 一、这个文件长什么样

- **位置**：`<projectRoot>/bible/world.json`
- **schema**：[`spec/schemas/WorldSetting.schema.json`](../../spec/schemas/WorldSetting.schema.json)
- **参考实例**：[`examples/short-story-001/bible/world.json`](../../examples/short-story-001/bible/world.json)
- **谁写**：`WorldBuilder` Agent（Stage 1）
- **谁读**：几乎所有 Agent；尤其 `SceneWriter` / `ContinuityChecker`

---

## 二、最小骨架

```jsonc
{
  "id": "world-<short-name>",
  "projectId": "my-first-novel",
  "createdAt": "2026-05-15T10:00:00Z",
  "name": "（世界名 / 主要场景概称）",
  "summary": "三五句话说清楚：在哪、什么时代、整体氛围。",
  "timeFrame": {
    "era": "当代中国",
    "startStoryTime": "2024-05-15T17:00:00",
    "endStoryTime":   "2024-06-06T17:00:00",
    "calendarNotes": "使用公历，时间精度到分钟。"
  },
  "places": [
    {
      "id": "loc-school-001",
      "name": "县一中",
      "kind": "school",
      "description": "1992 年建校的县级中学。",
      "atmosphere": "黄昏时光线斜照走廊。"
    }
  ],
  "socialContext": { "summary": "高考前一个月的县城高中。", "norms": [] },
  "specialRules": [],
  "glossary": [],
  "motifs": ["铃声", "黄昏的光"],
  "tabu": ["禁止涉及未成年人不当亲密关系"]
}
```

---

## 三、用 AI 操作

### 3.1 从零写

```text
请按 spec/agents/world-builder.md 担任 WorldBuilder。
我的故事：校园群像短篇，2024 年县城高中高三，三个学生最后一个月的细碎片段。
请写 bible/world.json，参考 spec/schemas/WorldSetting.schema.json：
- timeFrame: 2024-05-15 ~ 2024-06-06
- 至少 3 个 places（教室 / 走廊 / 校门口）
- 必填 tabu：禁止涉及未成年人不当亲密关系、禁止详细描写校园暴力
- motifs: 给 3-5 个意象词
完成后用 schema 自检。
```

### 3.2 增加一个新地点

```text
在 bible/world.json 的 places 里加一个 loc-canteen-001 食堂。
parentLocationId = loc-school-001。
氛围：饭点拥挤的金属碰撞声，午后空荡。
完成后保持 schema 校验通过。
```

### 3.3 加一条旅行连接（长篇相关）

```text
在 loc-school-001 上加一个 connection：
{ to: "loc-gate-001", mode: "walk", duration: "PT3M", conditions: "下课时拥堵" }
触发的规则是 R-LOCATION-TRAVEL-01：旅行时长合理性。
```

### 3.4 修改世界禁忌

```text
在 bible/world.json 的 tabu 数组加一条：
"禁止描写考试作弊的具体技术细节"。
然后让 continuity-checker 解释，下次写作时它如何识别这条 tabu。
```

---

## 四、手动编辑

### 4.1 `places[]` 关键字段

```jsonc
{
  "id": "loc-classroom-001",           // 必须 loc- 前缀
  "name": "高三（七）班 教室",
  "kind": "classroom",                  // 自由字符串，仅做标签
  "description": "教学楼五层最东侧。",
  "atmosphere": "黄昏时光线斜照课桌。", // 关键：影响 SceneWriter 的描写口吻
  "parentLocationId": "loc-school-001", // 嵌套关系
  "tags": ["主场景"],
  "connections": [                      // L2 长篇新加，可选
    {
      "to": "loc-corridor-001",
      "mode": "walk",
      "duration": "PT30S",              // ISO 8601 duration
      "conditions": "下课人流密集"
    }
  ]
}
```

> `id` 一旦在 events.jsonl 中出现，**就不能再改**，否则历史事件会指向幽灵地点。要改名只改 `name`。

### 4.2 `timeFrame`

- `startStoryTime` / `endStoryTime` 是**故事内**时间，不是真实时间；
- 必须可比较（ISO 8601 字符串即可，也允许虚构纪元如 `共和历-12 年-3 月`）；
- 注意：**Beats、Scenes、Events 的 storyTime 不允许超出这个区间**。

### 4.3 `tabu` 与 `specialRules`

- `tabu` 是「禁止出现的内容」，被 `R-TABU-01` 检查；
- `specialRules` 是「这个世界特殊运行规则」（如奇幻设定下"夜里不能点火"），被 `R-WORLD-RULE-01` 检查。

两者都是 Continuity Checker / Scene Writer 上下文里**永远会塞进去**的内容。**写得越具体，AI 越不会犯傻**。

### 4.4 `motifs`（意象 / 母题）

意象词决定整篇视觉记忆点。SceneWriter 会优先把它们织进描写。3-6 个最合适，太多会喧宾夺主。

### 4.5 `glossary`（术语表）

为故事内的「黑话」「专有称呼」做明确定义。例如：

```jsonc
{
  "term": "最后一排",
  "definition": "高三（七）班教室倒数第一排三个座位。",
  "aliases": ["后排", "末排"]
}
```

`R-NAME-01` 命名一致性会读这份表。

---

## 五、可演化字段（事件可改）

下表是会随 events.jsonl 演化的「世界状态」字段：

| 字段 | 演化触发 | 事件 kind |
|---|---|---|
| `places[].atmosphere` | scene 中明确改变了某地的状态 | `world_state_change` |
| 新增 / 移除 place | 角色发现新地点 / 地点消亡 | `world_state_change` |
| `socialContext.norms` | 整个社会规则发生变化 | `world_state_change` |

> 这些事件用法详见 [`events.md`](events.md)。

---

## 六、常见坑

- **id 用了中文或带空格**：模式必须 `^loc-[a-zA-Z0-9_-]{1,64}$`。
- **tabu 太空泛**："禁止暴力" → AI 不知该不该写打架。建议改成 "禁止详细描写流血伤害"。
- **specialRules 是「这个世界长这样」，不是「我希望 AI 这么写」**：前者是世界规则，后者去 `style.json` 写。
- **places 写得太详尽**：长描述会让 SceneWriter 误以为要在场景里展开。**给意境，不给百科**。

---

## 下一步

- 写完 world → 去 [`characters.md`](characters.md)
- 想批量加地点 / tabu → 翻 [`../reference/ai-prompts-cookbook.md`](../reference/ai-prompts-cookbook.md)
