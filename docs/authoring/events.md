# 事件源（Event Sourcing）

> `state/events.jsonl` 是世界的**唯一真理之源**。每一行是一条不可变的 Event。WorldSnapshot 由它回放得来。

---

## 一、这个文件长什么样

- **位置**：`<projectRoot>/state/events.jsonl`
- **格式**：JSON Lines（一行一条 Event）
- **schema**：[`spec/schemas/Event.schema.json`](../../spec/schemas/Event.schema.json)
- **参考实例**：[`examples/short-story-001/state/events.jsonl`](../../examples/short-story-001/state/events.jsonl)
- **谁写**：**绝大多数情况由编排器自动追加**；你只在「事件源回写 / 修补漏发」时手动追加
- **谁读**：所有 Agent 通过 `query_world_snapshot` 间接读

---

## 二、为什么用事件源

- **可重放**：删掉 `state/current.json`，从 events.jsonl 重放就能 100% 复原；
- **可审计**：所有"为什么这里 trust 变成 0.5"都能追溯到具体 event；
- **不可变**：events.jsonl 只追加，不修改、不删除（**唯一例外**：`chapter_rollback`，但也是追加一条新事件，不是删旧的）。

> 你**永远不要**直接删 events.jsonl 的某一行。要"撤销"某事件，请追加一条对冲事件。

---

## 三、24 种事件 kind 分类

```text
基础（编排器自动发）
├── scene_confirmed         一个 scene 被人工 ACCEPT
├── chapter_confirmed       一整章 ACCEPT
├── chapter_rollback        整章撤回
├── bible_revision          Bible（world/characters/outline/style）有非琐碎改动
└── project_milestone       项目级里程碑（init / chapter-split / final）

衍生（scene 落盘时同批 commit，校验追踪用）
├── goal_status_change      角色 goal 的 status / priority 变化
├── relationship_label_change   关系 label 跃迁（acquaintance → friend）
├── secret_revealed         秘密被某角色得知
├── foreshadow_opened       伏笔开启
├── foreshadow_closed       伏笔关闭
└── knowledge_acquired      角色掌握了某项新知识

长篇 / 状态变化（L2 引入）
├── offscreen_event         幕后发生的事（不在任何场景里展示）
├── time_skip               跨章时间跳跃
├── location_travel         一次明确的旅行
├── age_progression         角色年龄推进
├── character_introduced    新角色首次入场
├── character_exit          角色退场 / 死亡 / 失踪
├── subplot_started         副线开启
├── subplot_resolved        副线收束
├── world_state_change      世界状态变化（季节 / 政治 / 灾难）
├── wealth_level_change     角色物质水平变化（影响举止）
├── social_status_change    角色社会地位变化
├── possession_acquired     角色获得物品
└── possession_lost         角色失去物品

兜底
└── custom                  扩展自定义事件（必须填 customKind）
```

---

## 四、用 AI 操作

### 4.1 让 AI 帮你追加幕后事件（最常用）

```text
请在 state/events.jsonl 追加一条 offscreen_event：
- storyTime: 2024-06-04T10:00:00
- summary: 陈舟模考拿了年级第一，但他没告诉任何人
- participants: [ch-002]
- consequences: 无需修改 world snapshot 字段；仅作为事实存档
- informationPropagation.secret: true
（这条事件由 R-OFFSCREEN-EVENTS-01 要求显式存档，否则后续 scene 无法用「陈舟模考第一」这一信息）
```

### 4.2 时间跳跃

```text
ch-ep04 之前有 2 个月的 time skip。请追加 time_skip 事件：
- storyTime: 2024-08-15T08:00:00
- summary: 高考结束后两个月，林晓收到大学录取通知书
- consequences:
  - inc characters/ch-001/core/age/value +0
  - set characters/ch-001/core/emotionalState/mood "如释重负"
- 必须有 R-LONGFORM-CHRONOLOGY-01：把时间跳跃显式化
```

### 4.3 让 AI 校验已有事件

```text
请扫一遍 state/events.jsonl，检查：
1. realIndex 是否严格自增（从 1 开始无跳号）
2. scene_confirmed / chapter_confirmed 的 storyTime 是否严格单调
3. 所有 consequences.path 是否能正确指向 WorldSnapshot 字段
4. UUID 格式是否正确
报告所有问题，不直接改。
```

---

## 五、一条事件长这样

### 5.1 必填字段

```jsonc
{
  "id": "00000000-0000-4000-8000-000000000005",       // UUID v4
  "projectId": "my-first-novel",
  "kind": "scene_confirmed",
  "createdAt": "2026-05-14T15:20:00Z",                // 写入时的真实时间
  "storyTime": "2024-05-17T17:00:00",                 // 故事内时间
  "realIndex": 5,                                      // 全局自增序号
  "summary": "客观事件摘要（中文）。",
  "consequences": [                                    // 对 WorldSnapshot 的变更
    {
      "op": "merge",
      "path": "characters/ch-001/core/emotionalState",
      "value": { "mood": "感动", "stress": 0.4 },
      "note": "借伞事件后情绪变化"
    }
  ]
}
```

### 5.2 `consequences[]` 操作类型

| op | 含义 | value 类型 |
|---|---|---|
| `set` | 直接赋值 | 任意 |
| `add` | 数组追加一项 | 标量 / 对象 |
| `remove` | 删除数组中等于 value 的项 / 删除对象字段 | 与现值匹配 |
| `inc` | 数值增量（可负） | number |
| `mul` | 数值乘 | number |
| `merge` | 对象浅合并 | object |
| `relation_update` | 关系增量（专用） | metrics 增量 |

`path` 是相对 WorldSnapshot 根的 JSON Pointer 风格，不带前导 `/`，例如：

```
characters/ch-001/core/wealthLevel
relationships/rel-001-002
meta/completedChapterIds
```

### 5.3 `sourceRefs`（追溯锚点）

```jsonc
"sourceRefs": {
  "chapterId": "ch-ep02",
  "sceneId": "scene-ep02-01",
  "draftVersion": 2,
  "reviewSessionId": "rs-ep02-001"
}
```

不是必填，但**强烈建议**填，便于将来追问"这事是哪一场写的"。

### 5.4 `informationPropagation`（谁知道）

```jsonc
"informationPropagation": {
  "immediatelyKnownBy": ["ch-001", "ch-002"],
  "willKnowBy": [
    { "characterId": "ch-003", "knownAt": "2024-05-20T08:00:00", "via": "林晓告诉了她" }
  ],
  "secret": false
}
```

`R-KNOWLEDGE-01` 用它判断"某角色在某 storyTime 是否知道这事"。

### 5.5 `causes[]`（因果链）

```jsonc
"causes": [
  "00000000-0000-4000-8000-000000000003",
  "00000000-0000-4000-8000-000000000004"
]
```

列出**导致这件事的上游事件 ID**。`R-CAUSAL-01` 因果完整性会读这个字段。

---

## 六、追加事件的正确姿势

1. **找出当前最大 `realIndex`**：让 AI 读 events.jsonl 末尾一行。
2. **新事件 `realIndex = max + 1`**。
3. **生成 UUID v4**：让 AI 生成。
4. **`createdAt` 用当下时间**（ISO 8601 UTC）；`storyTime` 用故事内时间。
5. **追加（不是插入）到 events.jsonl 末尾**：

```bash
# 让 AI 把生成的 JSON 一行追加：
echo '{"id":"...","kind":"...","..."}' >> state/events.jsonl
```

6. **触发 WorldSnapshot 重新物化**：让编排器 / AI 跑 replay，更新 `state/current.json`。

> **不允许**在文件中间插入；**不允许**修改既存行。

---

## 七、想做某事

| 你想做的事 | 用哪种 event |
|---|---|
| 某角色突然获得 / 失去物品 | `possession_acquired` / `possession_lost` |
| 某角色变富 / 破产 | `wealth_level_change`（带 inc / set） |
| 某关系从 friend → enemy | `relationship_label_change` |
| 某秘密被知道了 | `secret_revealed`（带 `informationPropagation.willKnowBy`） |
| 一条伏笔铺开 | `foreshadow_opened`，summary 写清楚 hookId |
| 一条伏笔回收 | `foreshadow_closed`，summary 写清楚 hookId |
| 整章翻盘 | `chapter_rollback`（不要手删 manuscript） |
| Bible 期改了 outline 结局 | `bible_revision` |
| 自定义事件（扩展用） | `custom` + `customKind` |

---

## 八、常见坑

- **`realIndex` 跳号或重复**：模板会校验失败；replay 时拒绝处理后续事件。
- **手插行而非追加**：events 是 append-only，插入会破坏 replay 单调性。
- **`scene_confirmed` 的 `storyTime` 倒序**：违反 `R-TIME-01` 硬规则。
- **`offscreen_event` 没填 `informationPropagation`**：默认所有人都不知，导致后续 scene 上 R-KNOWLEDGE-01 报错。
- **`bible_revision` 没追加但 Bible 文件已改**：导致 events.jsonl ⇆ Bible 不一致，replay 失真。**改 Bible 一定要补一条 `bible_revision`**。
- **L2 长篇下 character_exit 没改 core.status**：违反 R-DEATH-PERMANENCE-01；事件 consequences 里要带 set status="dead/missing/..."。

---

## 九、回放与验证

模板内部假设：**删掉 `state/current.json`，从 `state/events.jsonl` 重放 = 完全相同的快照**（hash 对得上）。

让 AI 跑一次：

```text
请基于 spec/orchestrator/event-replay.md 的 replay 算法，
回放 state/events.jsonl 全部事件，生成 state/current.json 并打印 hash。
然后对比 state/current.json 现存内容的 hash。如不一致，报告差异。
```

不一致就说明某个事件 / 某个 consequence 写错了。

---

## 下一步

- 学完事件 → 章节级审稿见 [`hitl.md`](hitl.md)
- 想看具体 consequences path 怎么写 → 看 [`examples/short-story-001/state/events.jsonl`](../../examples/short-story-001/state/events.jsonl)
- 实现细节（编排器视角）→ [`spec/orchestrator/event-replay.md`](../../spec/orchestrator/event-replay.md)
