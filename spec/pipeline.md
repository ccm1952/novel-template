# 阶段流水线

本文件定义小说写作的标准阶段、阶段产物、阶段间的 Gate（验收门）、章节级的状态机，以及最大重试次数等运行时约束。

调用方实现的编排器必须按本规范执行流水线。

---

## 一、阶段总览

| 阶段编号 | 阶段 ID | 名称 | 主要 Agent | 产物 |
|---|---|---|---|---|
| 0 | `intake` | 立项 | IntakeAgent | `StoryBrief` |
| 1 | `preparation` | 准备 | WorldBuilder、CharacterDesigner、PlotArchitect、StyleCurator | Story Bible（`WorldSetting` + `Character[]` + `Relationship[]` + `StoryOutline` + `StyleProfile`） |
| 1.5 | `chapter-split` | 章节拆分 | ChapterSplitter | `Chapter[]` |
| 2 | `beat-planning` | Beat 规划 | BeatPlanner | `Beat[]`（按 chapter 分组） |
| 3 | `drafting` | 场景成稿 | SceneWriter、CharacterVoicer | `SceneDraft[]` |
| 3.5 | `ai-validation` | AI 自检 | ContinuityChecker、StyleAuditor | `Issue[]` + `GateDecision` |
| 3.6 | `hitl` | 人工审稿 | ReviewerLiaison | `RevisionBrief[]` / `ReviewSession` |
| 4 | `revision` | 修订（按需循环） | Reviser | `SceneDraft` 新版本 |
| 5 | `qa` | 终审 | ContinuityChecker（全文）、StyleAuditor（全文）、Director | 全文校验报告 |
| 6 | `delivery` | 交付 | （编排器） | 成稿 + 资产包 |

> 阶段 3 / 3.5 / 3.6 / 4 是**章节内**的循环子流程。一个章节通过 HITL 确认后才进入下一章节。
> 整部小说所有章节确认后，才进入阶段 5。

---

## 二、阶段详细约定

每个阶段的契约用如下结构表达：

```
inputs:      该阶段消费的 schema
outputs:     该阶段产出的 schema
agents:      参与的 Agent
gate:        阶段产物进入下一阶段前的强制校验项
retry:       同一阶段最大重试次数（超出则报警）
hitl:        本阶段是否允许 / 强制人工介入
```

下文逐阶段说明（详细的 Agent prompt 与 rule 触发条件由 B2 阶段的 `spec/agents/*` 与 `spec/rules/*` 给出，本文只列阶段级的约束）。

### Stage 0 · intake

```
inputs:  自由文本（用户输入需求）
outputs: StoryBrief
agents:  IntakeAgent
gate:
  - StoryBrief 通过 schema 校验
  - 必须包含 genre、targetWords、language、主题关键词
retry:   3
hitl:    可选（建议允许用户修改 brief 后再继续）
```

### Stage 1 · preparation

```
inputs:  StoryBrief
outputs: WorldSetting、Character[]、Relationship[]、StoryOutline、StyleProfile
agents:  WorldBuilder、CharacterDesigner、PlotArchitect、StyleCurator
gate:
  - 各产物通过 schema 校验
  - 角色 ≥ 2 且 goals 必须差异化（至少 2 个角色的主要 goal.type 不同）
  - 大纲必须包含明确的结局（结局节点是 Outline 的最后一个 node 且标记 isEnding=true）
  - StyleProfile 必须引用一个已注册的风格扩展
  - Director Rubric 评分 ≥ 阈值（详见 spec/rubrics/preparation.rubric.md，B2 阶段引入）
retry:   3
hitl:    可选；建议人工 review Story Bible
```

### Stage 1.5 · chapter-split

```
inputs:  StoryOutline、Character[]、Relationship[]、WorldSetting
outputs: Chapter[]
agents:  ChapterSplitter
gate:
  - 所有 Outline 的 keyNode 必须被至少一章覆盖（chapters 的 outlineNodeIds 并集 ⊇ 所有 keyNode）
  - 任意两章 storyTime 区间不重叠
  - 章节按 storyTime 单调递增
  - 每章 participantIds 必须是该 storyTime 区间内"存在"的角色
  - 章节张力曲线不允许连续 3 章为 1 级（最低）
  - 章节数在 specVersion 允许的区间内（MVP 短篇：3–6 章）
retry:   3
hitl:    可选
```

### Stage 2 · beat-planning

```
inputs:  Chapter（单章）+ Story Bible
outputs: Beat[]
agents:  BeatPlanner
gate:
  - 每个 beat 必须有明确目的（purpose 字段非空）
  - 每个 beat 在场角色必须 ⊆ 所属 Chapter 的 participantIds
  - beat 之间 storyTime 单调
  - 节奏分布满足 spec/rules/soft/S-PACE-01.yaml（B2 引入）
retry:   3
hitl:    可选（章节大纲层级，可人工调整）
```

### Stage 3 · drafting

```
inputs:  Beat（单个）+ WorldSnapshot（截至该 beat 的 storyTime） + StyleProfile
outputs: SceneDraft
agents:  SceneWriter（调用 CharacterVoicer 获取每个在场角色的意图）
gate:    （由 stage-3.5 ai-validation 接管）
retry:   N/A（不直接进入 gate，必由 3.5 检验）
hitl:    否（drafting 是纯 AI 阶段）
```

### Stage 3.5 · ai-validation

```
inputs:  SceneDraft、WorldSnapshot、StyleProfile、Character[]
outputs: Issue[]、GateDecision
agents:  ContinuityChecker、StyleAuditor
gate:
  - 0 个 critical issue
  - 总分 ≥ 阈值（rubric: scene-draft.rubric.md，B2 引入）
retry:   3（一旦超出，强制进入 hitl）
hitl:    否（AI 自检）
```

### Stage 3.6 · hitl

```
inputs:  SceneDraft + Issue[]
outputs: RevisionBrief[] / ChapterStatus（CONFIRMED 或 REVISING）
agents:  ReviewerLiaison
gate:
  - 章节状态必须最终走到 CONFIRMED 才能持久化为权威成稿
  - ReviewSession 完整保留所有讨论
retry:   N/A（由 maxDiscussionRounds 控制）
hitl:    是（强制）
```

详见 [`hitl-protocol.md`](hitl-protocol.md)。

### Stage 4 · revision

```
inputs:  SceneDraft + RevisionBrief
outputs: SceneDraft 新版本
agents:  Reviser
gate:
  - 修订必须覆盖 RevisionBrief.items 中所有 severity=must 的条目
  - 修订后重新走 stage 3.5 ai-validation
retry:   maxRevisionRounds（默认 3，可配置）
hitl:    否（修订完后回到 stage 3.6 让人重审）
```

### Stage 5 · qa（全文终审）

```
inputs:  manuscript/ 全部已 CONFIRMED 章节 + state/events.jsonl
outputs: 终审报告（continuity / style / pacing / coherence）
agents:  ContinuityChecker（全文模式）、StyleAuditor（全文模式）、Director
gate:
  - 全文 0 critical issue
  - 全文 rubric 评分 ≥ 阈值
  - 结局可达性已闭合（结局节点对应的章节存在且 CONFIRMED）
retry:   1（失败则进入"返工列表"，交由人工决定回到哪一章重写）
hitl:    可选（建议必经一次终审讨论）
```

### Stage 6 · delivery

```
inputs:  通过 Stage 5 的全部数据
outputs:
  - delivery/story.md           完整成稿
  - delivery/character-sheet.md 人物表
  - delivery/timeline.md        事件时间线
  - delivery/relationship-graph.md 关系演化
agents:  （由编排器编译，不需 LLM）
gate:    全部文件生成成功；交付包结构符合 spec/project-layout.md
retry:   3
hitl:    否
```

---

## 三、章节生命周期状态机

每个 `Chapter` 在自己的字段 `status` 中维护当前状态。状态机如下：

```
PLANNED
   │  (BeatPlanner 完成 + Beat[] 通过 Stage 2 gate)
   ▼
BEATS_READY
   │  (SceneWriter 完成所有 scenes)
   ▼
DRAFTING_DONE
   │  (Stage 3.5 ai-validation 通过)
   ▼
AI_VALIDATED
   │  (进入 HITL)
   ▼
AWAITING_HUMAN
   │
   ├─► HUMAN_DISCUSSING  ──┐  (HumanAction = discuss)
   │                        │
   ├─► HUMAN_REQUESTED_REVISION  (HumanAction = request_revision)
   │       │
   │       ▼
   │   REVISING
   │       │  (Reviser 完成 + Stage 3.5 重过)
   │       ▼
   │   AI_VALIDATED  ──► AWAITING_HUMAN  (循环)
   │
   └─► CONFIRMED  (HumanAction = accept)
            │
            ▼
        PERSISTED  (事件抽取 + manuscript/ 落盘)
```

合法转换矩阵详见 [`hitl-protocol.md`](hitl-protocol.md) 的"状态转换表"。

---

## 四、Gate 决策的统一格式

每次 Gate 校验产出一个 `GateDecision`（schema 见 `schemas/GateDecision.schema.json`），主要字段：

- `stage`：当前阶段 ID。
- `pass`：是否通过。
- `issues`：未通过时的 issue 列表（指向 `Issue.schema.json`）。
- `score`：rubric 评分（如有）。
- `retryHint`：如未通过且仍允许重试，给下一次执行的提示。
- `forceHumanIfFailAgain`：本次失败后若再次失败是否强制进入 HITL。

---

## 五、可重放性

Stage 3.6 之后所有写入 `state/events.jsonl` 与 `manuscript/` 的内容都不可变。修订一章只能：

- 在当前未 PERSISTED 时，通过 Reviser + HITL 循环；
- 在已 PERSISTED 后，通过显式的 **章节回滚** 操作（详见 [`persistence.md`](persistence.md)）。

任何阶段产物都可以由其上游产物 + 同版本 spec 重建，保证可重放与可审计。

---

## 六、运行时常量（默认值）

| 常量 | 默认值 | 配置位置 |
|---|---|---|
| `maxStageRetries` | 3 | `project.json.runtime.maxStageRetries` |
| `maxRevisionRounds` | 3 | `project.json.runtime.maxRevisionRounds` |
| `maxDiscussionRounds` | 10 | `project.json.hitl.maxDiscussionRounds` |
| `aiValidationCriticalThreshold` | 0 | `project.json.runtime.aiValidationCriticalThreshold` |
| `aiValidationScoreThreshold` | 0.75 | `project.json.runtime.aiValidationScoreThreshold` |
| `qaScoreThreshold` | 0.8 | `project.json.runtime.qaScoreThreshold` |

调用方可在 `project.json` 中覆盖任意默认值，但 `aiValidationCriticalThreshold` 不允许 > 0（即关键问题必须 0 容忍）。

---

## 七、长篇分支（lengthCategory ∈ {novella, novel}）

当 `project.lengthCategory` 为 `novella` 或 `novel` 时，本节内容**叠加**在上述主流程之上。短篇（flash / short）忽略本节。

### 7.1 Stage 1 · preparation 增量

- StoryOutline.subplots[] **必填**：每条副线含 throughline、involvedCharacters、expectedChapterSpan、priority；
- WorldSetting.places[].connections 建议填写：用于 R-LOCATION-TRAVEL-01；缺失时该规则降级；
- Character.core.status 默认 `alive`，可在准备阶段直接指定 `dead` 用于描述"故事开始前已死亡"的角色；
- StoryOutline.acceptableOpenHooks 用于声明「故事结束时可保留不关闭的开放伏笔」。

### 7.2 Stage 1.5 · chapter-split 增量

- 章节数允许范围扩展：novella 7–25 章；novel 25–80 章；
- ChapterSplitter 必须为每个 Chapter 填写 `subplotsTouched`（推进的副线 ID 列表）；
- 跨章 storyTime 跳跃必须显式：若 `chapter[N+1].storyTimeStart` 与 `chapter[N].storyTimeEnd` 跨度 > 24 小时（或 > 章节内最大场景间隔 × 2），编排器必须在 events.jsonl 中追加 `time_skip` 事件（R-LONGFORM-CHRONOLOGY-01）。

### 7.3 Stage 3 · drafting 增量

- 跨地点场景：若上一场景 location ≠ 当前场景 location，编排器在场景持久化时必须追加 `location_travel` 事件（R-LOCATION-TRAVEL-01）；
- 角色首次正式入场：必须有对应 `character_introduced` 事件；离场（搬走 / 死亡 / 失踪）必须有 `character_exit` 事件。

### 7.4 Stage 3.5 · ai-validation 增量

- 章节级 AI 自检后，编排器**额外**触发一次 `longform-continuity-auditor` 在 **incremental 模式** 下扫描：仅审计最新章对前面章节的影响（跨章时间 / 幕后缺口 / 死亡不可逆 / 角色弧 / 副线推进）；
- 该 Agent 产出 Issue 与章节级 Issue 合并到 stage 3.5 的 GateDecision；
- 任意 critical issue 仍走 0 容忍。

### 7.5 Stage 4.5 · 跨章一致性窗口扫描（新增）

每完成 N 章（N 默认 5，可由 `project.json.runtime.longformWindowSize` 配置），编排器触发 `longform-continuity-auditor` 在 **window 模式** 下扫描最近 N 章窗口：

```
inputs:  最近 N 章 + 截至这些章的 events / snapshots
outputs: Issue[] + 窗口报告
agents:  longform-continuity-auditor
gate:
  - 0 个 critical issue
  - 窗口内未关闭伏笔数 ≤ 阈值
  - 每个主要角色弧推进满足 S-CHAPTER-ARC-PROGRESS-01
  - 副线交织满足 S-SUBPLOT-INTERLEAVING-01
retry:   1（失败时返工，可触发某章回滚）
hitl:    可选（建议人工 review 窗口报告）
```

### 7.6 Stage 5 · qa 增量

- 全文终审除 ContinuityChecker / StyleAuditor 外，**必须**额外触发 `longform-continuity-auditor` 在 **final 模式** 下扫描全篇；
- 终审 GateDecision.dimensions 必须包含：`chronology` / `offscreen` / `travel` / `subplot` / `arc` / `worldbuilding` / `cadence` / `length-balance` / `death-permanence`；
- 全篇 `acceptableOpenHooks` 之外的 openHook 必须全部 closed；
- `R-COPY-AVOIDANCE-01` 与 `R-CONTENT-RATING-01` 必须在终审时跑一次全篇检查。

### 7.7 章节状态机扩展

长篇模式下，章节状态机额外允许：

- `PERSISTED → WINDOW_AUDIT_FAILED → REVISING`（由 7.5 触发的窗口扫描发现 critical issue）；
- `PERSISTED → ROLLBACK_PROPOSED`（由 longform-continuity-auditor 建议特定章节回滚）；
- 上述跳转走 `chapter_rollback` 事件，并打开新的 ReviewSession。

### 7.8 运行时常量补充

| 常量 | 默认值 | 配置位置 |
|---|---|---|
| `longformWindowSize` | 5 | `project.json.runtime.longformWindowSize` |
| `longformAuditMustPassBeforeChapter` | 章号每 5 章触发 | `project.json.runtime.longformAuditTriggerEveryN` |
| `qaAuditDimensions` | 见 7.6 | `project.json.runtime.qaAuditDimensions` |
| `lengthBalanceTolerance` | 0.4 | `project.json.runtime.lengthBalanceTolerance` |
