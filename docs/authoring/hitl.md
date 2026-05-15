# 章节级人工审稿（HITL）

> AI 写完一章 → AI 自检通过 → **暂停** → 你来 review → 接受 / 讨论 / 要求修订 → 落盘。

这是本模板**唯一强制**的人工流程。

---

## 一、为什么必须

短篇 7000 字 / 长篇数十万字，AI 总有"对得上 schema 但读起来不对"的时刻。
HITL 的目的是**让人在每章落盘前做一次最小成本的把关**，而不是写到最后通篇返工。

> 协议详情见 [`spec/hitl-protocol.md`](../../spec/hitl-protocol.md)。本文只讲**怎么用**。

---

## 二、状态机速览

```
PLANNED → BEATS_READY → DRAFTING_DONE → AI_VALIDATING
                                              │
                          ┌───────────────────┴───────────────┐
                          ▼                                   ▼
                     AI_VALIDATED                  ESCALATED_TO_HUMAN
                          │                                   │
                          ▼                                   ▼
                                AWAITING_HUMAN ◀──────────────┘
                                       │
        ┌──────────────────────────────┼──────────────────────────────┐
        ▼                              ▼                              ▼
HUMAN_DISCUSSING        HUMAN_REQUESTED_REVISION                   CONFIRMED
        │                              │                              │
        └──── 回到 AWAITING_HUMAN ─────┘                               ▼
                                       ▼                          PERSISTED
                                   REVISING
                                       │
                                       ▼
                                 AI_VALIDATING (回到上面循环)
```

- `AI_VALIDATED` / `ESCALATED_TO_HUMAN` 后 → 编排器自动转 `AWAITING_HUMAN` → **AI 暂停等你**；
- `PERSISTED` 是终态，除非显式 `chapter_rollback`。

---

## 三、你的动作有三种

打开 `drafts/<chapterId>/`，会有：

```
drafts/ch-ep02/
├── scene-01.draft.md          ← AI 写的草稿
├── scene-02.draft.md
├── ai-validation.json         ← AI 自检发现的 issue（如有）
└── review-session.json        ← 跟 AI 的讨论记录
```

### 动作 A · 讨论（不改字）

在 `review-session.json` 的 `messages` 数组里追加一条：

```jsonc
{
  "id": "msg-001",
  "role": "human",
  "ts": "2026-05-14T18:30:00Z",
  "content": "scene-02 第二段苏倩的语气太兴奋，跟她的 INFP 不符。我想知道你为什么这么写。",
  "refs": [
    { "type": "scene", "ref": "scene-ep02-02" },
    { "type": "paragraph", "ref": "scene-ep02-02:para-2" }
  ]
}
```

接着让 AI / Reviewer Liaison 回复。最多 `project.json.hitl.maxDiscussionRounds` 轮。

### 动作 B · 要求修订

写一份 `RevisionBrief`（位于 `drafts/<chapterId>/revision-briefs/rb-NNN.json`）：

```jsonc
{
  "id": "rb-001",
  "chapterId": "ch-ep02",
  "createdAt": "2026-05-14T18:35:00Z",
  "createdBy": "human",
  "scope": "scene",
  "targets": [{ "type": "scene", "ref": "scene-ep02-02" }],
  "directives": [
    {
      "kind": "rewrite",
      "instruction": "把 scene-02 第二段重写：苏倩改为犹豫语气，开口前先停顿，用动作代替直接情绪。",
      "preserve": ["事件发生时间", "在场人员", "对话内容主旨"]
    }
  ],
  "constraints": {
    "respectRules": ["R-VOICE-01", "S-SHOW-NOT-TELL-01"],
    "wordCountDelta": "±10%"
  }
}
```

`scope` 可选：`paragraph` / `scene` / `chapter`。`directives.kind` 可选：`rewrite` / `expand` / `compress` / `replace_motif` / `change_pov` / `tighten_pace` / `soften_tone` 等。

> 想要的修订**越具体越好**："scene-02 第二段重写，从林晓视角，用动作替换情绪直述" 远好于 "改得更好一些"。

让 AI 拿这个 rb-001 触发 Reviser → 自动重跑 AI 自检 → 回到 `AWAITING_HUMAN`，你再来。

### 动作 C · 接受 / 落盘

在 `review-session.json` 中 set `state: CONFIRMED`，编排器会：

1. 把 `drafts/<chapterId>/*.draft.md` 拼合写入 `manuscript/<chapterId>.md`；
2. 追加 `chapter_confirmed` 事件到 `state/events.jsonl`；
3. 同时 commit 衍生事件（goal_status_change / relationship_label_change / foreshadow_opened 等）；
4. 物化新的 `state/current.json`；
5. 章节 status → `PERSISTED`。

---

## 四、用 AI 协作

### 4.1 让 AI 担任 Reviewer Liaison

```text
请按 spec/agents/reviewer-liaison.md 担任 ReviewerLiaison。
当前 review-session.json 已有我的第一条消息：scene-02 第二段苏倩语气太兴奋。
请：
1. 解释你为什么这么写（参考 ch-003.json 的 personality.mbti）
2. 给我 2-3 个备选改法，每个 30 字以内描述
3. 等我决定，再准备 rb-001。
```

### 4.2 让 AI 帮你写 RevisionBrief

```text
基于我上一条消息，请生成一份 rb-001.json：
- scope: scene
- targets: scene-ep02-02
- directives: 把第二段重写，苏倩犹豫语气
- 触及规则: R-VOICE-01 / S-SHOW-NOT-TELL-01
- wordCountDelta: ±10%
完成后用 RevisionBrief.schema.json 自检。
```

### 4.3 让 AI 直接 ACCEPT（不推荐）

```text
review-session.json 设 state=CONFIRMED，触发落盘。
```

**仅在你已经看完整章、确定没问题时用**。模板默认 `autoAcceptIfNoIssue=false`，即"AI 自检 0 issue 也不自动接受"。

---

## 五、`ReviewSession` 关键字段

```jsonc
{
  "id": "rs-ep02-001",
  "chapterId": "ch-ep02",
  "state": "AWAITING_HUMAN",     // 见状态机
  "messages": [
    {
      "id": "msg-001",
      "role": "human | reviewer_liaison | reviser | director | system",
      "ts": "2026-05-14T18:30:00Z",
      "content": "...",
      "refs": [
        { "type": "scene", "ref": "scene-ep02-02" }
      ]
    }
  ],
  "revisionRound": 1,
  "createdAt": "2026-05-14T17:00:00Z"
}
```

完整 schema 见 [`spec/schemas/ReviewSession.schema.json`](../../spec/schemas/ReviewSession.schema.json)。

`messages[].refs[].type` 可选：

- `scene` / `paragraph` / `sentence` / `dialogue` / `beat`
- `character` / `relationship` / `event` / `outline_node`

引用越精确，Reviser 越知道改哪里。

---

## 六、最佳实践

1. **review 时先读 `ai-validation.json`**：AI 自检发现的所有 issue 都在那里，看一眼就知道有没有重大问题。
2. **优先用 refs 锁定位置**：句子级问题用 `paragraph` 或 `sentence` 引用，比"中间那一段"准 10 倍。
3. **不要直接改 draft.md 又同时讨论**：要么走 RevisionBrief，要么自己改；混用会让 Reviser 困惑。
4. **每次讨论后简短总结**：在最后一条消息里写"结论：要重写 scene-02 第二段"，给 Reviser 当输入。
5. **接受前过一遍 expectedConsequences**：对比 `chapters/chapters.json` 里该章的 `expectedConsequences`，看 AI 是否真的实现了。

---

## 七、想做某事

| 你想做的事 | 怎么做 |
|---|---|
| 临时跳过某章 HITL | `project.json.hitl.enabled` 临时 `false`，**强烈不建议** |
| 把这一章的审稿粒度切到 scene | `project.json.hitl.granularity: scene`；章节结束后改回 `chapter` |
| 回滚已 PERSISTED 的某章 | 追加 `chapter_rollback` 事件；旧版本归档到 `manuscript/.archive/` |
| 看历史几轮修订 | `drafts/<chapterId>/revisions/v1/` / `v2/` ... |
| 把一章撤销讨论重审 | 不可用。讨论是不可变的 audit trail；只能新开 rb-NNN |

---

## 八、常见坑

- **超过 `maxDiscussionRounds` 仍未决议**：编排器自动转 `ESCALATED_TO_HUMAN`，需要你直接动作（ACCEPT 或 RevisionBrief），不能再讨论。
- **`rb-NNN.json` 的 targets 引用了不存在的 scene**：Reviser 报错。改前先 `ls drafts/<chapterId>/`。
- **修订后 AI 自检又不过**：进 `revisionRound++`，超 `maxRevisionRounds` 后 `ESCALATED_TO_HUMAN`。这时候要么手动接受（带 issue），要么放弃这一章重写。
- **同一章并发开多个 ReviewSession**：不允许。`drafts/<chapterId>/review-session.json` 只有一个。

---

## 下一步

- 想看一份完整 HITL 流程长什么样 → [`examples/short-story-001/reviews/ch-ep02/session.json`](../../examples/short-story-001/reviews/ch-ep02/session.json) + [`rb-ep02-001.json`](../../examples/short-story-001/reviews/ch-ep02/rb-ep02-001.json)
- 落盘后想理解事件怎么记 → [`events.md`](events.md)
