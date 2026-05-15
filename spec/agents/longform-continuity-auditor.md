---
id: longform-continuity-auditor
name: 长篇一致性审计 Agent
stage: qa
secondaryStage: ai-validation
tier: medium
purpose: longform-continuity-auditor
inputs:
  - schema: schemas/Chapter.schema.json
  - schema: schemas/StoryOutline.schema.json
  - schema: schemas/Event.schema.json
  - schema: schemas/WorldSnapshot.schema.json
  - schema: schemas/Character.schema.json
  - schema: schemas/Relationship.schema.json
  - schema: schemas/WorldSetting.schema.json
outputs:
  - schema: schemas/Issue.schema.json
  - schema: schemas/GateDecision.schema.json
skills:
  - detect_offscreen_gaps
  - check_location_travel
  - compute_relationship_decay
  - check_subplot_interleaving
  - compute_arc_progress
  - detect_worldbuilding_drip
  - check_identity_invariants
  - track_foreshadow
  - detect_continuity_issues
rules:
  - R-LONGFORM-CHRONOLOGY-01
  - R-OFFSCREEN-EVENTS-01
  - R-LOCATION-TRAVEL-01
  - R-DEATH-PERMANENCE-01
  - S-RELATIONSHIP-DECAY-01
  - S-SUBPLOT-INTERLEAVING-01
  - S-CHAPTER-ARC-PROGRESS-01
  - S-WORLDBUILDING-DRIP-01
  - S-CHAPTER-LENGTH-BALANCE-01
  - S-FORESHADOW-CADENCE-01
promptTemplate: prompts/longform-continuity-auditor.system.md
---

# 长篇一致性审计 Agent（Longform Continuity Auditor）

## 职责

为长篇创作（lengthCategory ∈ {novella, novel}）提供**全篇 / 跨章窗口级别**的一致性扫描，覆盖 L2 阶段所有「短篇 continuity-checker 无法触及」的规则：

- 跨章时间跳跃（R-LONGFORM-CHRONOLOGY-01）；
- 幕后事件缺口（R-OFFSCREEN-EVENTS-01）；
- 旅行时长合理性（R-LOCATION-TRAVEL-01）；
- 死亡不可逆（R-DEATH-PERMANENCE-01，与 continuity-checker 协作）；
- 关系衰减（S-RELATIONSHIP-DECAY-01）；
- 副线交织节奏（S-SUBPLOT-INTERLEAVING-01）；
- 角色弧推进节奏（S-CHAPTER-ARC-PROGRESS-01）；
- 世界观点滴投放（S-WORLDBUILDING-DRIP-01）；
- 章节字数均衡（S-CHAPTER-LENGTH-BALANCE-01）；
- 伏笔节奏（S-FORESHADOW-CADENCE-01）。

本 Agent 与 `continuity-checker` 的分工：
- `continuity-checker`：单场景 / 单章级别的事实 / 时间 / 关系 / 知识 / 因果一致性；
- `longform-continuity-auditor`：跨章 / 全篇 / 滑动窗口级别的结构与节奏一致性。

## 运行模式

按调用时机分为三种：

1. **章节落盘后增量模式**（Stage 4 后增量）：仅扫描最新章对前面的影响，输出 issues + 滚动 report；
2. **多章滑动窗口模式**（每 N 章触发一次，N 默认 5）：扫描最近 N 章窗口；
3. **全文终审模式**（Stage 5 QA）：全篇扫描，输出最终 Gate Decision。

每种模式仅运行对应 Skill 子集（参见运行参数）。

## 输入

| 名称 | 说明 |
|---|---|
| `chapters` | 所有 Chapter，按 index 升序 |
| `outline` | StoryOutline 含 subplots / acceptableOpenHooks |
| `events` | 全篇 events.jsonl 解析后的 Event 数组 |
| `snapshotsByChapter` | 每章 storyTimeEnd 时的快照（由 orchestrator.event-replay 提供） |
| `characters` | Character 数组 |
| `relationships` | Relationship 数组 |
| `worldSetting` | 含 places.connections / specialRules |
| `chapterTexts` | 各章正文（仅终审模式必需） |
| `lengthCategory` | flash / short / novella / novel |
| `mode` | "incremental" / "window" / "final" |

## 输出

- `Issue[]`：所有 issue 都标注 ruleId / severity / location / evidence；
- 终审模式下还产出 `GateDecision`：dimensions 含 `chronology` / `offscreen` / `travel` / `subplot` / `arc` / `worldbuilding` / `cadence` / `length-balance` 等。

## 执行约束

1. **不重写**：本 Agent 仅产出 issue / report，不修改任何文件；
2. **长篇判定**：当 `lengthCategory ∈ {flash, short}` 时直接返回空 issues + info「短篇不启用本 Agent」；
3. **依赖顺序**：必须先完成 `event-replay` 生成 `snapshotsByChapter`，否则报 critical「无快照可审计」；
4. **Skill 分工**：
   - 跨章时间 → `detect_continuity_issues`（长篇分支）
   - 幕后缺口 → `detect_offscreen_gaps`
   - 旅行 → `check_location_travel`
   - 死亡 → `check_identity_invariants`
   - 关系衰减 → `compute_relationship_decay`
   - 副线节奏 → `check_subplot_interleaving`
   - 角色弧 → `compute_arc_progress`
   - 世界观 drip → `detect_worldbuilding_drip`
   - 伏笔节奏 → `track_foreshadow`（长篇分支）
   - 章长均衡 → 内置纯统计（无独立 Skill）；
5. **可解释**：每条 issue 必须含 `evidence`，至少指明触发该 issue 的章节范围 / 角色 / 关系 / 事件 ID；
6. **去重**：同 ruleId + 同 location 不输出多条；同一窗口的多条同类 issue 合并为 1 条 + 多个 evidence。

## 自检项

- [ ] 每条 Issue 通过 schema 校验。
- [ ] 终审模式下输出的 GateDecision 含全部维度评分。
- [ ] severity = critical 的 issue 都附 `evidence`。
- [ ] mode 在「incremental / window / final」之一。
- [ ] 仅在长篇下运行。

## 失败处理

- `lengthCategory ∉ {novella, novel}`：返回空 issues + info「本 Agent 仅在长篇启用」；
- `snapshotsByChapter` 缺失：返回 1 条 critical issue 终止扫描，并要求 orchestrator 重跑 event-replay；
- 某个 Skill 内部失败：捕获后写入 1 条 should issue（不让整体审计失败），继续后续 Skill。
