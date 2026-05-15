# 章节级人工审稿协议（HITL）

HITL（Human-in-the-Loop）是本框架的**强制性**章节级人工介入机制。AI 写完并自检通过后，必须经由人类审稿、讨论、确认才能落盘为权威成稿。本文给出协议、状态机、数据结构与回调接口。

---

## 一、最小审稿单位：章节

- 一个完整章节的所有场景写完且 AI 自检通过后，作为一个整体进入 HITL；
- 不支持以"单场景"为审稿单位（防止人类反复在场景层面纠结，丢失章节整体节奏）；
- 章节通过 HITL 后，整章一次性 CONFIRMED；
- 极个别情况（如最后一章太长）调用方可在 `project.json.hitl.granularity` 中将粒度临时调整为 `scene`，但 MVP 默认是 `chapter`。

---

## 二、章节状态机

```
PLANNED
   │
   ▼
BEATS_READY
   │
   ▼
DRAFTING_DONE              ← Stage 3 完成
   │
   ▼
AI_VALIDATING              ← Stage 3.5 进行中
   │
   ├─ AI 通过 ───────────► AI_VALIDATED
   │                           │
   │                           ▼
   │                       AWAITING_HUMAN
   │                           │
   │      ┌────────────────────┼────────────────────┐
   │      ▼                    ▼                    ▼
   │  HUMAN_DISCUSSING   HUMAN_REQUESTED_REVISION  CONFIRMED
   │      │                    │                    │
   │      └────────► (回到 AWAITING_HUMAN 或 进入 REVISING) ─┘
   │                           │                    │
   │                           ▼                    ▼
   │                       REVISING               PERSISTED
   │                           │
   │                           ▼
   │                       AI_VALIDATING (重新校验)
   │                           │
   │                           └──────► AI_VALIDATED ─► AWAITING_HUMAN (循环)
   │
   └─ AI 不通过 + 超过 maxRevisionRounds ───► ESCALATED_TO_HUMAN
                                                  │
                                                  ▼
                                              AWAITING_HUMAN
```

### 合法转换表

| 当前状态 | 允许的下一状态 | 触发者 |
|---|---|---|
| PLANNED | BEATS_READY | BeatPlanner 完成 |
| BEATS_READY | DRAFTING_DONE | SceneWriter 完成全部场景 |
| DRAFTING_DONE | AI_VALIDATING | 编排器 |
| AI_VALIDATING | AI_VALIDATED / ESCALATED_TO_HUMAN | AI 校验结果 |
| AI_VALIDATED | AWAITING_HUMAN | 编排器（自动转入 HITL） |
| AWAITING_HUMAN | HUMAN_DISCUSSING / HUMAN_REQUESTED_REVISION / CONFIRMED | 人类操作 |
| HUMAN_DISCUSSING | AWAITING_HUMAN / HUMAN_REQUESTED_REVISION / CONFIRMED | 人类操作或讨论轮数耗尽 |
| HUMAN_REQUESTED_REVISION | REVISING | 编排器 |
| REVISING | AI_VALIDATING | Reviser 完成 |
| ESCALATED_TO_HUMAN | AWAITING_HUMAN | 编排器（自动转入 HITL） |
| CONFIRMED | PERSISTED | 编排器（落盘成功） |
| PERSISTED | （终态，除非显式回滚） | — |

### 终态

- `PERSISTED`：本章节工作完结。
- 除非显式 `chapter_rollback`，否则不可回退。

---

## 三、数据结构

### ReviewSession

存于 `drafts/<chapterId>/review-session.json`。详见 `schemas/ReviewSession.schema.json`。

关键字段：

```jsonc
{
  "id": "rs-ch-ep01",
  "chapterId": "ch-ep01",
  "state": "AWAITING_HUMAN",
  "messages": [
    {
      "id": "msg-001",
      "role": "human | reviewer_liaison | reviser | director | system",
      "ts": "2026-05-14T18:30:00Z",
      "content": "对话内容（自由文本）",
      "refs": [
        { "type": "scene", "ref": "scene-ch-ep01-02" },
        { "type": "paragraph", "ref": "scene-ch-ep01-02:para-5" }
      ]
    }
  ],
  "revisionBriefs": ["rb-001", "rb-002"],
  "draftVersions": [
    ["scene-ch-ep01-01:v1", "scene-ch-ep01-02:v1"],
    ["scene-ch-ep01-01:v2", "scene-ch-ep01-02:v2"]
  ],
  "finalConfirmedBy": "human-id-or-null",
  "discussionRoundCount": 3,
  "maxDiscussionRounds": 10,
  "createdAt": "2026-05-14T18:00:00Z",
  "updatedAt": "2026-05-14T19:30:00Z"
}
```

### RevisionBrief

存于 `drafts/<chapterId>/revision-briefs/<id>.json`。详见 `schemas/RevisionBrief.schema.json`。

关键字段：

```jsonc
{
  "id": "rb-001",
  "chapterId": "ch-ep01",
  "fromHuman": true,
  "author": "human-id",
  "createdAt": "2026-05-14T18:30:00Z",
  "overallIntent": "minor_fix | rewrite | discuss | accept",
  "items": [
    {
      "target": { "type": "scene | paragraph | line | character | fact", "ref": "scene-ch-ep01-02" },
      "issue": "林晓这里的反应不符合她内向的人设",
      "suggestion": "改为低头不语而不是反驳",
      "severity": "must | should | nice"
    }
  ],
  "discussionRefs": ["msg-002", "msg-003"]
}
```

---

## 四、HumanAction（来自人类的指令）

调用方需把人类作家的操作归一化为以下三种：

```ts
type HumanAction =
  | { kind: "accept";
      comment?: string;
      humanId: string }
  | { kind: "request_revision";
      brief: RevisionBriefDraft;
      humanId: string }
  | { kind: "discuss";
      message: string;
      refs?: MessageRef[];
      humanId: string };
```

`RevisionBriefDraft` 可以是结构化的，也可以是一段自由文本——若是后者，ReviewerLiaison Agent 会调用 `parse_human_feedback` Skill 将其转化为标准的 `RevisionBrief`。

---

## 五、运行时回调接口

调用方必须为每个 Project 实现以下两个回调（Promise / Async API 均可）：

```ts
// 当章节进入 AWAITING_HUMAN 状态时调用
presentDraftToHuman(
  chapterId: string,
  draftBundle: SceneDraftBundle,
  issues: Issue[],
  reviewSession: ReviewSession,
): Promise<HumanAction>;

// 当章节修订完后再次进入 AWAITING_HUMAN 时调用
presentRevisedDraft(
  chapterId: string,
  draftBundle: SceneDraftBundle,
  diffWithPrevVersion: SceneDraftDiff[],
  issues: Issue[],
  reviewSession: ReviewSession,
): Promise<HumanAction>;
```

实现示例（如 CLI、Web UI、聊天 Bot）可以让用户：

- 看到该章节所有 scene draft 的拼合预览；
- 看到 AI 自检的 Issue 列表；
- 看到完整的 ReviewSession 对话历史；
- 选择 accept / 给出修订建议 / 提问讨论。

---

## 六、ReviewerLiaison 行为

ReviewerLiaison Agent 是 HITL 阶段的"协调者"，职责：

1. **接收人类输入**：解析为 `HumanAction`；
2. **解析自由文本**：若 `HumanAction.kind === "request_revision"` 且 brief 为自由文本，调用 `parse_human_feedback` Skill 转为结构化 `RevisionBrief`；
3. **解释 AI 自检结果**：把 `Issue[]` 翻译成人类易读的中文描述；
4. **辅助讨论**：在 `discuss` 时给出基于 Story Bible 的解释（例如"林晓这样反应符合她的 MBTI=INFP"），但**不直接改稿**；
5. **维护 ReviewSession**：所有讨论、Brief、版本变更都记录到 `review-session.json`；
6. **检测讨论上限**：当 `discussionRoundCount >= maxDiscussionRounds` 时，强制结束讨论，要求人类做最终决定（accept / request_revision）。

ReviewerLiaison **绝对禁止**：

- 自行修改 SceneDraft（修订必须由 Reviser Agent 完成）；
- 假冒人类身份发言；
- 主动跳过 HITL 进入 CONFIRMED。

---

## 七、Reviser 行为

收到 `HumanAction.kind === "request_revision"` 后：

1. ReviewerLiaison 把 `RevisionBrief` 写入 `revision-briefs/`；
2. 章节状态转入 `REVISING`；
3. Reviser Agent 读取：
   - 当前 SceneDraft；
   - RevisionBrief；
   - 该章节关联的 WorldSnapshot 与 StyleProfile；
4. 产出新版本 SceneDraft，存入 `drafts/<chapterId>/revisions/v<N>/scene-XX.draft.md`，并把"当前版本"覆盖为新版本；
5. **必须**覆盖 RevisionBrief.items 中所有 `severity = must` 的条目；
6. 修订完成后回到 `AI_VALIDATING`（重跑 Stage 3.5）。

---

## 八、讨论上限处理

- `maxDiscussionRounds` 默认 10；
- 每次 `kind = "discuss"` 计为 1 轮；
- 达到上限时，ReviewerLiaison 自动追加一条 `role: "system"` 消息提示"讨论轮数已达上限，请做最终决定"；
- 此时只接受 `accept` 或 `request_revision`，拒绝继续 `discuss`。

---

## 九、自动接受策略（可选）

`project.json.hitl.autoAcceptIfNoIssue` 默认 `false`。若设为 `true`：

- 当 AI 校验 0 issue 且 rubric 分 ≥ 阈值时，章节直接进入 `CONFIRMED`（跳过 AWAITING_HUMAN）；
- 否则进入正常 HITL 流程。

**推荐保持 false**，确保人类对每章都有最终决定权。

---

## 十、ESCALATED_TO_HUMAN（紧急升级）

AI 修订超过 `maxRevisionRounds` 仍未通过 AI 自检时：

- 章节状态转入 `ESCALATED_TO_HUMAN`；
- 自动进入 AWAITING_HUMAN；
- ReviewSession 中追加 `role: "system"` 消息，列出所有未解决的 Issue 与修订历史；
- 人类此时有完整上下文做最终决定（可强制 accept、改章节计划、或退到上一阶段重做）。

---

## 十一、HITL 的审计

所有 HITL 操作必须保留：

- ReviewSession（含完整消息历史）；
- 每个 RevisionBrief；
- 每个版本的 SceneDraft（保留在 `revisions/`）。

这些资产是该 Project 创作过程的真实记录，应被 git 追踪。

---

## 十二、与持久化的关系

- ReviewSession 与 RevisionBrief 是**工作区**数据，存在 `drafts/<chapterId>/`；
- 它们随章节落盘（PERSISTED）后不再修改；
- 落盘后可保留以供事后审计，也可由调用方选择归档或清理（默认保留）；
- 章节回滚时，旧的 ReviewSession 移到 `drafts/<chapterId>/.archive/<timestamp>/`，新的会话重新创建。

---

## 十三、安全建议

- 调用方应区分"作者"与"协作者"身份（`HumanAction.humanId`），便于多人协作时审计；
- 建议在落盘前最后一次人工确认时，强制要求作者本人 ID 而非协作者 ID；
- MVP 不强制做权限校验，但保留 `humanId` 字段。
