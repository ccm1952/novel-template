# 关系（Relationships）

> 角色之间的关系网。**有向**：A 对 B 的态度 ≠ B 对 A 的态度。

---

## 一、这个文件长什么样

- **位置**：`<projectRoot>/bible/relationships.json`
- **格式**：JSON 数组，每个元素是一条 Relationship
- **schema**：[`spec/schemas/Relationship.schema.json`](../../spec/schemas/Relationship.schema.json)
- **命名**：`rel-<fromId 后缀>-<toId 后缀>`，例如 `rel-001-002`
- **参考实例**：[`examples/short-story-001/bible/relationships.json`](../../examples/short-story-001/bible/relationships.json)
- **谁写**：`CharacterDesigner`（初值）/ `evolve_relationship` Skill（演化）
- **谁读**：`SceneWriter` / `CharacterVoicer` / `ContinuityChecker`

---

## 二、最重要的两件事

### 关系是**有向**的

每对角色 **两条记录**：A→B 一条，B→A 一条。例如：

```jsonc
[
  { "id": "rel-001-002", "from": "ch-001", "to": "ch-002", ... },
  { "id": "rel-002-001", "from": "ch-002", "to": "ch-001", ... }
]
```

林晓信任陈舟（trust=0.4），不代表陈舟也同样信任林晓。**永远成对维护**。

### 关系**不能跳级**

`R-REL-01` 硬规则：单个场景内 `metrics.trust` 变化不能超 ±0.3，`affection` 不能超 ±0.25。
意味着「刚认识 → 死党」必须经过若干 scene 的演化，**不能一步登天**。

---

## 三、用 AI 操作

### 3.1 初始化关系矩阵

```text
当前 bible/characters/ 下已有 ch-001 林晓、ch-002 陈舟、ch-003 苏倩。
请按 spec/schemas/Relationship.schema.json 生成 bible/relationships.json：
- 林晓 ↔ 陈舟：表面 acquaintance，但林晓对陈舟的 respect 略高（0.45），
  trust / affection 接近 0；陈舟对林晓略微敬重但 affection=0
- 林晓 ↔ 苏倩：best_friend，trust >= 0.7
- 陈舟 ↔ 苏倩：acquaintance，平淡
每对必须双向各一条。完成后用 schema 自检。
```

### 3.2 让 AI 检查初值是否合理

```text
请扫一遍 bible/relationships.json，检查：
1. 每对角色是否都是双向两条
2. 是否有 friend 但 trust < 0 的逻辑矛盾
3. metrics 是否符合 -1..1 / 0..1 的取值范围
4. label 与 metrics 是否一致（如 enemy 但 affection=0.5 就是冲突）
报告所有问题，不要直接改。
```

### 3.3 单场景内的关系变化（事件驱动）

正常情况下你**不用手改**：scene 落盘时 `evolve_relationship` 会自动算出增量，写进 `state/events.jsonl` 的 `consequences.relation_update`。

如果要手动追加：

```text
请追加一条事件 rel-update：
- 类型: scene_confirmed
- storyTime: 2024-05-17T17:00:00
- consequences: relation_update path=relationships/rel-001-002 trust:+0.15
- summary: 借伞事件后林晓对陈舟信任显著上升
注意：单次变化不能超过 R-REL-01 的阈值（±0.3）。
```

---

## 四、手动编辑

### 4.1 一条关系长这样

```jsonc
{
  "id": "rel-001-002",
  "from": "ch-001",
  "to": "ch-002",
  "label": "acquaintance",                  // 见下方枚举
  "metrics": {
    "trust": 0.20,
    "affection": 0.05,
    "respect": 0.45,
    "dependency": 0.00,
    "rivalry": 0.00,
    "intimacy": 0.05
  },
  "stage": "initial",                        // initial / forming / stable / shifting / broken / repaired
  "history": [],                             // 关系变化大事记，scene 落盘自动追加
  "secrets": [
    { "description": "...", "knownBy": ["ch-001"] }
  ],
  "createdAt": "2026-05-10T11:30:00Z"
}
```

### 4.2 `label` 枚举（必选其一）

```
stranger / acquaintance / friend / close_friend / best_friend
rival / enemy
mentor / student
lover / ex_lover
family / parent / child / sibling
colleague / subordinate / superior
ally / adversary
unknown / other
```

`other` 时填 `labelCustom`（如「网友」「师徒+情敌」）。

### 4.3 `metrics` 六维

| 维度 | 范围 | 含义 |
|---|---|---|
| `trust` | -1..1 | 信任度 |
| `affection` | -1..1 | 喜爱 / 厌恶 |
| `respect` | -1..1 | 尊重 |
| `dependency` | -1..1 | 依赖（一方对另一方的需要） |
| `rivalry` | 0..1 | 竞争 / 对抗强度 |
| `intimacy` | 0..1 | 心理亲密 / 自我暴露 |

> **`rivalry / intimacy` 不能为负数**。"互相讨厌" = 用 `affection` 负值，不是负的 `intimacy`。

### 4.4 `secrets[]`：单方面知道的事

```jsonc
"secrets": [
  { "description": "林晓没和苏倩说她真正想去省外", "knownBy": ["ch-001"] }
]
```

`knownBy` 列出**知道这个秘密的角色**。`R-KNOWLEDGE-01` 会用它判断 scene 里某角色能不能说出这个秘密。

---

## 五、演化（自动）

模板在每个 `scene_confirmed` 落盘时，会基于 scene 内的互动自动算 `relation_update`：

```jsonc
{
  "op": "relation_update",
  "path": "relationships/rel-001-002",
  "value": { "trust": 0.15, "affection": 0.05, "intimacy": 0.05 },
  "note": "借伞事件"
}
```

这个 `value` 是**增量**，不是绝对值。WorldSnapshot replay 时会累加。

### 长篇关系衰减（L2）

`S-RELATIONSHIP-DECAY-01` 软规则：两个角色连续 N 章没有互动，关系会按 `compute_relationship_decay` Skill 算法**自动衰减**。
短篇通常不触发（章数太少）；中长篇会写进 events.jsonl 作为单独的 `relationship_label_change` 事件。

---

## 六、想做某事，该怎么改

| 你想做的事 | 怎么做 |
|---|---|
| 加一对新关系 | 加两条 rel-XXX-YYY / rel-YYY-XXX |
| 删一对关系 | 不要删 history；改 `label` 为 `stranger` 并把 metrics 清零，加一条 `relationship_label_change` 事件 |
| 让两个人从陌生人到死党 | **不要一步改 Bible**，让故事用 scene 推动；如果要在 Bible 期就预设关系，提高初始 metrics 即可 |
| 改某个 secret 的 knownBy | scene 落盘时由 `secret_revealed` 事件自动改；手改请走 `bible_revision` |

---

## 七、常见坑

- **只写一条方向**：忘了 reverse，结果 `evolve_relationship` 找不到回边崩。永远双向。
- **label 与 metrics 矛盾**：`enemy` 但 `affection > 0` → ContinuityChecker 会报告但不拒。**逻辑上 AI 会不知所措**。建议保持一致。
- **关系演化爆表**：一章里反复挑战 R-REL-01。一般是 SceneWriter 把"剧情高潮"误以为"关系飞跃"。请到 review 阶段拆成多场景。
- **`from` / `to` 用了错误的 ID 格式**：必须 `^ch-...`。

---

## 下一步

- 关系配好了 → 去 [`outline-and-subplots.md`](outline-and-subplots.md)
- 看 history 怎么自动写 → 去 [`events.md`](events.md)
