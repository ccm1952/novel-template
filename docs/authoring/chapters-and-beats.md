# 章节 / Beats / 场景

> Bible 之后、写作之前的两道拆分：先把大纲拆成**章节**，再把每章拆成**Beats**（场景骨架），最后由 SceneWriter 生成 **SceneDraft**。

---

## 一、三层结构

```text
Outline (节点级)            ← bible/outline.json
   │
   ▼
Chapter[]  (章级)            ← chapters/chapters.json   ← Stage 1.5 ChapterSplitter
   │
   ▼
Beat[]     (场景骨架)         ← beats/<chapterId>.json   ← Stage 2  BeatPlanner
   │
   ▼
SceneDraft (完整成稿草稿)     ← drafts/<chapterId>/scene-XX.draft.md   ← Stage 3 SceneWriter
   │
   ▼
Manuscript (确认成稿)         ← manuscript/<chapterId>.md
```

每层都有自己的 schema：
- [`Chapter.schema.json`](../../spec/schemas/Chapter.schema.json)
- [`Beat.schema.json`](../../spec/schemas/Beat.schema.json)
- [`SceneDraft.schema.json`](../../spec/schemas/SceneDraft.schema.json)

实例参考 [`examples/short-story-001/`](../../examples/short-story-001/) 的 `chapters/` / `beats/` / `drafts/`。

---

## 二、章节（Chapter）

### 2.1 用 AI 拆章节

```text
请按 spec/agents/chapter-splitter.md 担任 ChapterSplitter。
读 bible/outline.json / characters/* / world.json。
写 chapters/chapters.json：
- 短篇，3 章
- 每章覆盖至少 1-2 个 isKeyNode=true 的节点
- 章节间 storyTime 单调不重叠
- tensionLevel 推荐 [2, 3, 5]，不允许连续 3 章都 1 级
- 每章给 estimatedWords、pov、participantIds
完成后用 Chapter.schema.json 自检。
```

### 2.2 一条章节长这样

```jsonc
{
  "id": "ch-ep02",                           // ★ ch-ep<2-4 位数字>
  "projectId": "my-first-novel",
  "index": 2,
  "title": "雨",
  "summary": "周五放学突然下雨；陈舟借伞给林晓。",
  "storyTimeStart": "2024-05-17T17:00:00",
  "storyTimeEnd": "2024-05-20T08:00:00",
  "participantIds": ["ch-001", "ch-002"],
  "primaryLocation": "loc-classroom-001",
  "outlineNodeIds": ["node-003-rain", "node-004-notice"],
  "actId": "act-02",
  "actPosition": "turn",                     // setup / rising / turn / climax / falling / resolution
  "tensionLevel": 3,
  "estimatedWords": 2500,
  "pov": "ch-001",
  "purpose": "让两人隐性距离缩短一次，但任何一方都不说出口。",
  "expectedConflicts": ["...", "..."],
  "expectedConsequences": ["..."],
  "beatIds": ["beat-ep02-01", "beat-ep02-02"],
  "sceneIds": ["scene-ep02-01", "scene-ep02-02"],
  "status": "PLANNED",                       // 见下方状态机
  "subplotsTouched": ["sub-001-rumor"],      // L2 长篇：副线推进追踪
  "createdAt": "2026-05-12T16:30:00Z"
}
```

### 2.3 状态机

`Chapter.status` 从 `PLANNED` 一路推进到 `PERSISTED`。详见 [`hitl.md`](hitl.md) 的「章节状态机」。

> **你只读 status，不要手改**。状态推进由编排器在 gate 通过 / 人工确认时自动推进。

### 2.4 想做某事

| 你想做的事 | 怎么做 |
|---|---|
| 重新拆章节 | 删 `chapters/chapters.json`，让 ChapterSplitter 重跑；旧版可由 git 找回 |
| 合并两章 | 删后一章，把它的 nodeIds / Beats / 场景合并到前一章；同步删除 `beats/<旧 id>.json` 与 `drafts/<旧 id>/` |
| 拆分一章 | 反向操作；要重跑 BeatPlanner |
| 改 storyTimeStart/End | 必须保持章节之间不重叠且单调；改完最好让 ContinuityChecker 全章扫描一遍 |

---

## 三、Beats（场景骨架）

### 3.1 用 AI 写 Beats

```text
请按 spec/agents/beat-planner.md 担任 BeatPlanner。
为 ch-ep02 写 beats/ch-ep02.json：
- 章节总长 2500 字，拆 2 个 beat（约各 1200 字）
- beat-ep02-01: 周五傍晚教室外，借伞；POV=ch-001
- beat-ep02-02: 周一早自习前，还伞 + 同桌一句话；POV=ch-001
每个 beat 必须有 purpose、storyTime、location、participantIds、conflictHooks（至少 1 个）
完成后用 Beat.schema.json 自检。
```

### 3.2 一个 beat 长这样

```jsonc
{
  "id": "beat-ep02-01",                     // beat-<chapterId>-<2 位数字>
  "projectId": "my-first-novel",
  "chapterId": "ch-ep02",
  "index": 1,
  "title": "突降雨与借伞",
  "purpose": "用一个最小动作建立 trust 的累积起点。",
  "storyTime": "2024-05-17T17:00:00",
  "duration": "约 8 分钟",
  "location": "loc-corridor-001",
  "participantIds": ["ch-001", "ch-002"],
  "pov": "ch-001",
  "outlineNodeIds": ["node-003-rain"],
  "conflictHooks": [
    { "description": "林晓不知道该不该接陈舟的伞。" }
  ],
  "subplotsTouched": []                     // 可选，长篇用
}
```

### 3.3 想做某事

| 你想做的事 | 怎么做 |
|---|---|
| 一章里加一个新场景 | 在 `beats/<chapterId>.json` 数组中插入新 beat，调整 `index`；同步在 `chapters/chapters.json` 该章 `beatIds` / `sceneIds` 数组里加 |
| 删一个场景 | 删 beat 对象 + 对应 `drafts/<chapterId>/scene-XX.draft.md`；如果已落盘到 manuscript，需要先做 `chapter_rollback` 事件 |
| 调场景顺序 | 改 `index`；注意 `storyTime` 必须随之单调 |

---

## 四、场景草稿（SceneDraft）

### 4.1 一份草稿长这样

`drafts/<chapterId>/scene-01.draft.md`，**前置 YAML frontmatter + Markdown 正文**：

```markdown
---
id: scene-ep02-01
chapterId: ch-ep02
beatId: beat-ep02-01
storyTime: 2024-05-17T17:00:00
participants: [ch-001, ch-002]
location: loc-corridor-001
pov: ch-001
draftVersion: 1
status: DRAFTING
generatedAt: 2026-05-14T18:00:00Z
---

# Scene 01

正文……
```

`status` 取值：`DRAFTING` / `AI_VALIDATING` / `AI_VALIDATED` / `IN_REVIEW` / `REVISING` / `CONFIRMED` / `PERSISTED`。

### 4.2 草稿与修订快照

每一轮修订都会保存到 `drafts/<chapterId>/revisions/v1/`、`v2/`...：

```
drafts/ch-ep02/
├── scene-01.draft.md         ← 最新版本
├── scene-02.draft.md
├── ai-validation.json        ← AI 自检结果
├── review-session.json       ← HITL 讨论记录
├── revision-briefs/          ← 你提的修订建议
│   ├── rb-001.json
│   └── rb-002.json
└── revisions/
    ├── v1/
    │   ├── scene-01.draft.md
    │   └── scene-02.draft.md
    └── v2/
        └── scene-01.draft.md
```

**`draft.md` 总是指向最新**；旧版在 `revisions/`。

### 4.3 你应该手动编辑吗？

**不推荐**直接改草稿正文。原因：

- 改完不通过 AI 自检，可能犯 R-VOICE-01 / R-KNOWLEDGE-01 等规则；
- 编排器无法追溯你这次改了什么，影响 HITL 记录。

**正确姿势**：
- 局部改：在 `review-session.json` 里发讨论消息 → 让 Reviser 改；
- 整章重写：要求一次新的 revision，写一份 `rb-NNN.json`；
- 一两句改：可以直接改，但**必须** bump `draftVersion` 并触发一次 AI 自检。

---

## 五、合稿（Manuscript）

```text
manuscript/ch-ep02.md
```

章节最终 CONFIRMED 后，由编排器自动从 drafts 拼合而成，**不带 frontmatter**，纯 Markdown 正文。**这是不可变的权威成稿**。

如果想回滚整章：用 `chapter_rollback` 事件，旧版本会自动归档到 `manuscript/.archive/<timestamp>/`。

---

## 六、关键 gate

| 阶段 | gate 检查 |
|---|---|
| chapter-split | 所有 keyNode 被覆盖；章间 storyTime 单调不重叠；连续 3 章 ≠ 1 级张力 |
| beat-planning | 每个 beat 有 purpose；beat 之间 storyTime 单调；冲突点至少 1 个 |
| drafting | 由 ai-validation 接管 |
| ai-validation | 0 个 critical issue；总分 ≥ `aiValidationScoreThreshold` |
| hitl | 人工 ACCEPT |

详见 [`spec/pipeline.md`](../../spec/pipeline.md) 二、三节。

---

## 七、常见坑

- **章节 `id` 用了不规范的格式**：必须 `^ch-ep[0-9]{2,4}$`。和角色 ID `ch-NNN` 不冲突（角色是 3 位数字，章节带 `ep`）。
- **Beat 的 `participantIds` 不是 Chapter `participantIds` 的子集**：违反 `R-PRESENCE-01`。
- **Beat 的 `storyTime` 没在所属 Chapter 的区间内**：违反 chapter-split gate。
- **改了 `chapters.json` 但忘了改 `bible/outline.json`**：终审会发现 outline 节点没被任何 chapter 引用。
- **手改 draft 后忘了 bump `draftVersion`**：编排器会以为没改，跳过自检。

---

## 下一步

- 章节落盘后要审稿 → 去 [`hitl.md`](hitl.md)
- 场景写完后想理解事件怎么追加 → 去 [`events.md`](events.md)
