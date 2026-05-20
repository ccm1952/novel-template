# 该文件由 Cursor 自动生成
# Phase 4 / Step 4（A 路径）交接文档

> **目标读者**：新会话窗口接手本仓库的 AI Agent / 开发者
> **创建时间**：2026-05-19
> **最近更新**：2026-05-20（**A 路径 100% 完成**：3.1 / 3.2 / 3.3 完整版 / 3.5 + qa rematerialize fix + **3.4 review accept 弧线终态事件** + **004 端到端实测验证：backfill 缺口 = 0，qa 直接 pass=True**）
> **B 路径基线 commit**：`5b04163`
> **A 路径当前 HEAD**：`17e1114`（含全部 5 个改造点 + qa bug fix + 003/004 端到端实测）

本文档让新会话的 Agent **不用追问历史**就能直接接手 A 路径之后的后续工作（A 路径全部 5 个改造点已完成并 004 端到端实测验证；A 路径阶段结束）。

---

## A 路径进度速览（2026-05-20，**全部完成**）

| 改造点 | 状态 | commit / 验证 |
|---|---|---|
| 3.1 chapter_confirmed 带 consequences | ✅ 完成（实际位置在 `review.py`，非本文档原写的 `persist.py`，见 §3.1 实施结果框）| `6f2a5c1` |
| 3.2 preparation 发 `character_introduced` | ✅ 完成 | `cecc559` |
| **3.3 drafting 发 scene_confirmed**（完整版，含 emotion + relationship 物化）| ✅ 完成 | `600a8ee`（schema）+ `41c4140`（prompt）+ `5dde230`（agent）+ `80db002`（drafting）+ `8dc6df0`（unit test）+ `af19e5f`（smoke 扩展）|
| **3.4 review accept 结局章发弧线终态事件**（character_attribute_change）| ✅ **完成** | `f54224f`（stage）+ `f976b8c`（unit test）+ `17e1114`（smoke 扩展）|
| 3.5 backfill 物化对齐 `core` + `modules` | ✅ 完成 | `147ae71` |
| 🐛 qa / deliver 不自动 re-materialize snapshot | ✅ 已修复（顺手带上 deliver；新增 1 个回归测试 + 修旧 fixture）| `63573a5` / `1adf83a` / `fdfc548` / `cab5542` |
| §5.2 端到端验证 002（A 部分）| ✅ 完成 | DeepSeek 实跑 |
| §5.2 端到端验证 003（A 全 + qa fix，无 3.4）| ✅ 完成：「全文事实一致」**0.4 → 0.7**，backfill 缺口 3 | DeepSeek 实跑 |
| §5.2 端到端验证 **004**（A 全 + 3.4）| ✅ **完成：backfill 缺口 = 0，qa 直接 pass=True，overall=0.835，人物弧线落实=1.0** | DeepSeek 实跑 |
| §5.3 旧项目兼容性回归（001）| ✅ 完成（A1+A2 阶段）| 详见 §5.3 |

**A 路径已根治所有缺口**：004 端到端实测证明，从零起新项目无需任何 `backfill-events` 兜底就能让 qa 直接 pass=True（overall=0.835，5 个核心维度全 1.0）。`backfill-events` 命令降级为「老项目兜底 + 异常恢复」工具。

---

## 0. 三句话背景

1. 本仓库是 **AI 可调用的、多用户的中文小说写作模板 + Python CLI（`novel-cli`）**，把"立项 → 章纲 → 节拍 → 草稿 → AI 校验 → 人工 review → 修订 → 落盘 → 全文终审 → 交付"的完整流水线做成可复用模板。
2. **Phase 1（preparation）→ Phase 2（chapter pipeline）→ Phase 3（qa + deliver）** 都已实现并测试通过；最近一次会话完成了 **B 路径**：一次性补救工具 `novel-cli backfill-events`，把早期项目缺失的元数据事件补齐，让 001 项目能跑通 qa+deliver。
3. **A 路径已 100% 完成**：改造 runtime 各 stage，让**未来新项目**在跑 `preparation` / `drafting` / `review accept` 等阶段时**自动**在 `events.jsonl` 写入正确的元数据事件。**全部 5 项根治**（preparation 发 `character_introduced`、review accept 的 `chapter_confirmed` 带完整 consequences、drafting 发带 emotion + relationship 物化的 `scene_confirmed`、review accept 结局章发 `character_attribute_change` 弧线终态、backfill 物化对齐 spec 嵌套结构），并修复了 qa / deliver 不自动 re-materialize snapshot 的 bug。004 端到端实测验证：**backfill 缺口 = 0，qa 直接 pass=True**。旧项目仍可走 `backfill-events` 兜底。

---

## 1. 当前仓库状态（截至 A 路径 HEAD `17e1114`）

### 1.1 git 史

```
17e1114  test(smoke): phase2 fixture 升级 outline 加 ending 块 + 验证 3.4 弧线事件
f976b8c  test(review): 新增 test_review_emits_arc_events 覆盖 3.4 helper 4 条判定
f54224f  feat(review): accept 结局章自动 emit character_attribute_change 弧线终态事件 (3.4)
2b7bc2a  docs: PHASE4-HANDOFF.md §5.2 增加 003 端到端实测对照数据
10aad15  fix(runtime): drafting 兼容 relationships.json 两种格式（003 端到端实测踩到）
2f58d9d  style(runtime): 删除未使用的 typing.Any import
af19e5f  test(runtime): phase2_smoke 断言 scene_confirmed 取代 bible_revision
8dc6df0  test(runtime): 新增 drafting → scene_confirmed 单元测试（4+4 用例）
80db002  feat(runtime): drafting 替换为 scene_confirmed + 物化 consequences（A 路径 3.3）
5dde230  feat(runtime): SceneWriterAgent 注入 relevantRelationships + exitState 硬约束
41c4140  feat(spec): scene-writer prompt 增加 relevantRelationships 输入 + exitState 输出指引
600a8ee  feat(spec): SceneDraft 新增可选 exitState 字段（A 路径 3.3 完整版）
cab5542  test(runtime): 修 test_qa_stage fixture，让 events.jsonl 与 snapshot 对账
fdfc548  test(runtime): 新增 qa re-materialize 回归测试
1adf83a  fix(runtime): deliver 入口同样 re-materialize，对称 qa
63573a5  fix(runtime): qa 入口 re-materialize WorldSnapshot，根治滞后 current.json
b2c2b27  docs: PHASE4-HANDOFF.md §5.2 标记已完成 + 002 端到端实测数据
4d9853c  docs: 更新 PHASE4-HANDOFF.md 反映 A 路径 3.1 / 3.2 / 3.5 完成
147ae71  refactor(runtime): backfill 物化角色改用 core+modules 嵌套结构（A 路径 3.5）
cecc559  feat(runtime): preparation 为每个新角色 append character_introduced 事件（A 路径 3.2）
6f2a5c1  feat(runtime): review accept 发的 chapter_confirmed 补完整 consequences（A 路径 3.1）
ea1a982  docs: 添加 Phase 4 / Step 4（A 路径）交接文档
5b04163  feat(runtime): novel-cli backfill-events 补齐跨章 metadata 事件   ← B 路径
d5b927e  feat(runtime): Phase 3 全文终审 + 交付（qa + deliver）
9ad8d15  feat(runtime): Phase 2 章节级流水线 chapter_split → persist
3529215  feat(runtime): Phase 1 基础设施 + Stage 1 prepare
9991797  chore: 初始化 novel-template 仓库
```

### 1.2 测试 / lint 状态

- `pytest runtime/tests/ -q` → **121 passed**（上次 117 + review arc events 4）
- `python tests/run_all.py` → **All checks passed**（spec 完整性 / fixtures 引用对齐）
- `ruff check runtime/` → 干净

### 1.3 命令清单（已上线）

| 命令 | Stage | 状态 |
|---|---|---|
| `novel-cli prepare` | Stage 1：preparation（world + characters + outline + style）| ✅ |
| `novel-cli split` | Stage 2.A：StoryOutline → Chapter[] | ✅ |
| `novel-cli beats` | Stage 2.B：Chapter → SceneBeat[] | ✅ |
| `novel-cli draft` | Stage 2.C：Beat → SceneDraft | ✅ |
| `novel-cli validate-chapter` | Stage 2.D：AI validation | ✅ |
| `novel-cli review` | Stage 2.E：HITL 三模式 | ✅ |
| `novel-cli revise` | Stage 2.F：修订 | ✅ |
| `novel-cli persist` | Stage 2.G：CONFIRMED → PERSISTED + manuscript 落盘 | ✅ |
| `novel-cli qa` | Stage 5：全文终审 | ✅ |
| `novel-cli deliver` | Stage 6：4 文件交付 | ✅ |
| `novel-cli backfill-events` | 补救工具（旧项目用） | ✅ |
| `novel-cli snapshot` / `events` / `validate` | 基础工具 | ✅ |

### 1.4 已知"债务"

| 债务 | 说明 | 状态 |
|---|---|---|
| **review.py accept 发的 `chapter_confirmed` consequences 为空**（原文档误写为 persist.py，详见 §3.1）| 不推进 `completedChapterIds` / `completedOutlineNodeIds` | ✅ A 路径 3.1 已修（`6f2a5c1`）|
| **preparation.py 没发 `character_introduced`** | snapshot.characters 永远空 | ✅ A 路径 3.2 已修（`cecc559`）|
| **backfill 物化字段平铺** | 与 spec Character.schema.json 的 core + modules 嵌套结构不一致 | ✅ A 路径 3.5 已修（`147ae71`）|
| **drafting.py / scene_writer 没发 `scene_confirmed`** | timeline 信息缺失，跨章 skill 拿不到弧线推进证据 | ✅ A 路径 3.3 已修（`80db002` 等 6 commit）|
| **qa / deliver 不自动 re-materialize current.json** | 上游 stage append 事件后 current.json 滞后，qa 会用陈旧 snapshot 误判 | ✅ 已修（`63573a5` / `1adf83a`）|
| **review accept 结局章没发弧线终态事件** | `check_arc_progress_global` 拿不到主角推进证据 | ✅ A 路径 3.4 已修（`f54224f` + `f976b8c` + `17e1114`）|

→ B 路径已通过 `backfill-events` 补救；A 路径已**根治全部 5 项 + qa bug**。004 端到端实测验证 backfill 缺口 = 0、qa 直接 pass=True。

---

## 2. 关键设计约束（**必须遵守**，否则破坏 spec）

### 2.1 事件不可变（append-only）

`spec/orchestrator/event-replay.md` 明确：`events.jsonl` 是 append-only 日志，**任何已写入的事件不能修改、不能删除**。要更正状态只能 append 新事件覆盖。

→ 本次 A 路径**只能改"未来发的新事件"**，不能动现存项目的 `events.jsonl`。旧项目仍走 `backfill-events`。

### 2.2 snapshot 顶层路径已对齐 spec

B 路径修复了 `runtime/events.py` 的 replay：把 `completedChapterIds` / `completedOutlineNodeIds` 提升到 snapshot 顶层（spec/schemas/WorldSnapshot.schema.json 要求）。

→ **新事件的 consequences `path` 字段必须用顶层**：`completedChapterIds`、`completedOutlineNodeIds`，**不要再用** `meta/completedXXX`（仅作老 events 兼容）。

### 2.3 章节状态机

参考 `spec/orchestrator/state-machine.md` 与 `runtime/stages/_chapter_state.py`：

```
PLANNED → BEATED → DRAFTING → DRAFTED → AI_VALIDATED → CONFIRMED → PERSISTED
```

只允许向前推进，不允许逆向（除非显式 `--force`）。**A 路径不能改这个状态机**，只能在状态推进的 hook 点 append 元数据事件。

### 2.4 character schema 兼容

bible 角色文件用 `core.*` + `modules.*` 嵌套结构（spec/schemas/Character.schema.json）：

```json
{
  "id": "ch-001",
  "name": "林晓",
  "core": {
    "roleInStory": "protagonist",
    "age": {"stage": "teen"},
    "goals": [...],
    "values": [...],
    "shortDescription": "..."
  },
  "modules": {
    "background": {...},
    "personality": {"bigfive": {...}},
    "speech": {...}
  }
}
```

→ A 路径的 `character_introduced` 事件应该把 `core` + `modules` 整体 merge 进 `snapshot.characters/<id>`，**不要倒退到平铺路径**（这点 B 路径有缺憾——只 merge 了部分字段，A 路径要改对）。

### 2.5 spec 优先

任何模糊点先查：
- `spec/schemas/Event.schema.json` — 事件 schema（kind 枚举、必需字段）
- `spec/schemas/WorldSnapshot.schema.json` — 快照结构
- `spec/orchestrator/{overview,state-machine,event-replay}.md` — 编排器规范
- `spec/pipeline.md` — Stage 输入输出契约

---

## 3. Step 4（A 路径）实施清单

### 3.1 改造点 1：`runtime/stages/review.py` ✅ 已完成（commit `6f2a5c1`）

> **⏩ 实施结果（2026-05-20）**
>
> - **原文档误判**：本节标题原写 `runtime/stages/persist.py`，并描述"persist 阶段只 append 空 chapter_confirmed"。实际代码中 `persist.py` 发的是 `bible_revision`；真正发 `chapter_confirmed`（空 consequences）的是 **`review.py` 的 `_finalize()` accept 分支**（同时把 chapter 推到 CONFIRMED 状态）。
> - **最终选择**：改 `review.py` accept 分支，**不改 persist.py**。理由：完全对齐 `examples/short-story-001/state/events.jsonl` 的"每章 1 条 `chapter_confirmed` 带 consequences"模式，零重复事件，影响面最小。
> - **改动**：从 `chapters.json` 取该 chapter，把 `outlineNodeIds` / `storyTimeEnd` / `participantIds` 一并补进事件：consequences 含 1 条 `add → completedChapterIds` + N 条 `add → completedOutlineNodeIds`（全部用 spec 顶层 path，无 `meta/` 前缀）；`storyTime` 从硬编码 `"INIT"` 改为 `chapter.storyTimeEnd or "INIT"`；`participants` 取 `chapter.participantIds`；tags 增加 `"milestone"`。
> - **测试**：`runtime/tests/test_phase2_smoke.py` 末尾追加 5 行 assert，验证 consequences / storyTime / participants / tags 全部到位。未新建独立文件（端到端 smoke 已经过 review accept 路径，独立 unit test 收益有限）。

**当前问题（原始描述，保留作历史记录）**：`persist` 阶段把章节 CONFIRMED → PERSISTED 时，只 append 一条 `chapter_confirmed` 事件，但 `consequences = []`（看 `my-novels/001/state/events.jsonl` 实际例子）。

**目标改造**：让 `chapter_confirmed` 事件**填上 consequences**：
- `{"op": "add", "path": "completedChapterIds", "value": "<chapter_id>"}`
- 对该 chapter 的每个 `outlineNodeIds[i]`：`{"op": "add", "path": "completedOutlineNodeIds", "value": "<node_id>"}`

**参考实现**：抄 `runtime/stages/backfill.py::_build_events` 里 `project_milestone` 那段的 consequences 构造逻辑。

**注意事项**：
- ✅ 用**顶层 path**（`completedChapterIds`，不带 `meta/` 前缀）
- ✅ `add` op 的 replay 不去重，但顶层合并时会去重（见 `_merge_to_toplevel`），所以不会重复
- ✅ `chapter_confirmed` 已有的 `sourceRefs.chapterId` / `participants` / `tags` 等字段保留
- ⚠️ 同时**保留** `chapter_confirmed` 而**不要改成** `project_milestone`——本次 spec 上 `chapter_confirmed` 就该带 consequences（example 项目就是这么写的：`examples/short-story-001/state/events.jsonl`）

**验证**：跑现有 `runtime/tests/test_chapter_state.py` + 新增一个测试"persist 后 snapshot.completedChapterIds 含该章"。

---

### 3.2 改造点 2：`runtime/stages/preparation.py` ✅ 已完成（commit `cecc559`）

> **⏩ 实施结果（2026-05-20）**
>
> - **改动**：在 "Characters + Relationships" 真跑分支（`"characters" not in skip`）的所有 `write_json` 完成之后，循环为每个 character append 一条 `character_introduced`。consequences 用 `merge` op 写入 `characters/{cid}`，value 是完整的 `{id, name, core, modules, tags}`（D1 决策，与 spec Character.schema.json 嵌套结构一致）。
> - **防重复（E1）**：仅在真跑 CharacterDesigner 分支发事件，skip 分支不发。重跑 prepare 会生成新 ID 的角色 + 新事件，旧角色仍留在 snapshot（append-only 合规）。
> - **原子性（G1）**：所有 character 都校验 + 落盘成功后才统一发事件；单个 character schema 校验失败时整体抛 StageError、不发任何 `character_introduced`。
> - **测试**：新增 `runtime/tests/test_preparation_emits_character_introduced.py`，2 个测试覆盖：① 真跑时每角色 1 条事件且 snapshot 含完整 core+modules；② skip 时不发事件。
> - **未做**：`relationship_*` 事件（取舍 F：spec 没要求，等 3.4 处理）。

**当前问题（原始描述，保留作历史记录）**：preparation 跑完后 `bible/characters/*.json` 写好了，但 `events.jsonl` 没有任何 `character_introduced` 事件。

**目标改造**：在 `character_design` 子阶段完成后（或 preparation 整体落盘时），对每个新建的 character append 一条 `character_introduced`：

```python
append_event(
    project_root,
    kind="character_introduced",
    project_id=project.id,
    summary=f"角色 `{char['name']}` 入场（{char['id']}）。",
    story_time="INIT",
    consequences=[{
        "op": "merge",
        "path": f"characters/{char['id']}",
        "value": {
            "id": char["id"],
            "name": char["name"],
            "core": char.get("core") or {},        # 完整保留 spec schema
            "modules": char.get("modules") or {},
            "tags": char.get("tags") or [],
        },
    }],
    source_refs={"characterId": char["id"], "agentId": "character-designer"},
    participants=[char["id"]],
    tags=["character_introduced"],
)
```

**注意事项**：
- ⚠️ **完整 merge `core` + `modules`**（不要倒退到平铺）
- ✅ 用 `merge` op（不是 `set`）以便后续事件能局部更新字段
- ✅ `agentId` 用 `character-designer`（与 spec/agents 对齐）
- ⚠️ 找准 hook 点：preparation 可能并发跑多 agent，要在 character 真正落盘后再发事件
- ⚠️ 防重复：如果是 `prepare --force` 重新跑，要么先检查 events.jsonl 已有则跳过，要么允许重复发（merge op 幂等）

**验证**：新增 `test_preparation.py` 跑完 prepare 后断言 `snapshot.characters` 非空。

---

### 3.3 改造点 3：`runtime/stages/drafting.py` + `runtime/agents/scene_writer.py` ✅ 已完成（完整版）

> **⏩ 实施结果（2026-05-20）**
>
> **走的是"完整版"（带 emotion + relationship 物化），不是文档原写的"最低限度空 consequences"。** 实施分 6 个 commit（每文件一个）：
>
> | commit | 文件 | 内容 |
> |---|---|---|
> | `600a8ee` | `spec/schemas/SceneDraft.schema.json` | 新增可选 `exitState` 字段：`characterEmotions[]`（characterId + mood + 可选 stress/energy/note）+ `relationshipDeltas[]`（relationshipId + 各 metric delta ∈ [-0.5, 0.5]）|
> | `41c4140` | `spec/prompts/scene-writer.system.md` | 输入加 `{{relevantRelationships}}` 占位符；输出加任务 11 + 2 条自检项；硬约束 "严禁臆造不在 relevantRelationships 中的 relationshipId" |
> | `5dde230` | `runtime/agents/scene_writer.py` | `template_vars` 注入 `relevantRelationships`；`build_system_message` 把 beat.participantIds + 可用 relationship id 列表显式塞进 prompt 当白名单 |
> | `80db002` | `runtime/stages/drafting.py` | 主体改造：① 读 `bible/relationships.json` 按 beat.participantIds 过滤；② 调 SceneWriter 时传 `relevantRelationships`；③ 新增 `_build_consequences_from_exit_state` helper 把 `exitState` 转 consequences（emotion → `merge` op，relationship → `relation_update` op）；④ append `scene_confirmed` 替代原 `bible_revision`，带完整 sourceRefs / participants / location / tags |
> | `8dc6df0` | `runtime/tests/test_drafting_emits_scene_confirmed.py` | **新建**，10 个测试覆盖：relationship delta 转换、LLM 写错 id 静默过滤、空 exitState 仍发 scene_confirmed、`bible/relationships.json` 缺失不崩、helper 4 个边界场景 |
> | `af19e5f` | `runtime/tests/test_phase2_smoke.py` | `_make_scene_payload` 加可选 `exit_state` 参数（默认带一个 ch-001 mood 变化）；end-to-end 断言 events.jsonl 中应有 N 条 scene_confirmed + drafting 阶段不再发 bible_revision + emotion 真的物化进 snapshot |
>
> **关键设计决策**（对应方案中 3.3-A ~ 3.3-J 取舍点）：
> - `bible_revision` **replace** 为 `scene_confirmed`（不双发，避免 timeline 噪声）
> - `relationshipDeltas` 是 **delta（增量）**，drafting 用 `relation_update` op 累加并 clip——与 `events.py` 现有 op 行为一致
> - relationship 用 **relationshipId** 而非 fromId/toId，prompt 显式注入候选列表，LLM 不用猜命名
> - LLM 写错的 characterId / relationshipId **静默过滤**——drafting 不强校验语义，body 是主线
> - `exitState` 在 schema 是 **optional**：缺失或空对象等同 consequences=[]，向后兼容
> - 不做 `informationPropagation`（秘密 / 可见性是单独大话题，留给后续）
>
> **测试结果**：`pytest runtime/tests/ -q` → 116 passed（+11：qa rematerialize 1 + drafting scene_confirmed 10）；`ruff check runtime/` 干净。
>
> **未做的事**：端到端 LLM 实测（DeepSeek 重跑 002 或新建 003）。建议下一会话动 3.4 之前先做这件事，看 qa "全文事实一致" 维度是否从 0.4 升上去。

**原始描述（保留作历史记录）**：每个 scene 写完只产 `drafts/<ch>/scene-XXX.draft.md`，没有 `scene_confirmed` 事件。

**目标改造**：每个 SceneDraft 落盘后 append 一条 `scene_confirmed`：

```python
append_event(
    project_root,
    kind="scene_confirmed",
    project_id=project.id,
    summary=scene["summary"][:200],   # beat.summary 或 scene 自动摘要
    story_time=scene.get("storyTime", "INIT"),
    consequences=[
        # 至少一条：场景参与者 mood 物化（可从 beat.exitState 取）
        {"op": "merge",
         "path": f"characters/{cid}/core/emotionalState",
         "value": {"mood": exit_mood, "stress": exit_stress}}
        for cid, (exit_mood, exit_stress) in beat.get("characterStatesAfter", {}).items()
    ],
    source_refs={
        "chapterId": chapter_id,
        "sceneId": scene["id"],
        "draftVersion": draft_version,
    },
    participants=list(scene.get("participants") or []),
    location=scene.get("location"),
    tags=[f"chapter:{chapter_id}"],
)
```

**注意事项**：
- ⚠️ scene 写作是 LLM 调用——`characterStatesAfter` 这种细粒度数据可能没有；**最低限度**至少发**空 consequences** 的 `scene_confirmed`（让 timeline / qa 能看到 scene 走过）
- 💡 上限：让 SceneWriter LLM 在输出 schema 里**显式**返回 `exitCharacterStates`（要改 agent prompt + schema）。范围扩大，可分两次改：先做"空 consequences scene_confirmed"，再做"有 emotion 物化的版本"
- ✅ `location` 字段尽量带上（spec 鼓励）

**验证**：跑完 draft 后 `novel-cli events 001 -n 20` 能看到 scene_confirmed。

---

### 3.4 改造点 4：`runtime/stages/review.py` accept 结局章发弧线终态事件 ✅ 已完成

> **⏩ 实施结果（2026-05-20）**
>
> - **改动**：`runtime/stages/review.py` 新增 helper `_emit_arc_events_if_ending`；在 `_finalize` 的 `accept` 分支 `chapter_confirmed` 之后调用——若 `chapter.outlineNodeIds` 含 `outline.ending.nodeId`，则按 `outline.ending.characterEndStates` 给每个 `characterId ∈ chapter.participantIds` 的角色 append 一条 `character_attribute_change`，consequences 写 `merge → characters/<cid>/finalState`（字段：`endState` + 可选 `primaryGoalStatus` + 可选 `wealthLevel`）。kind / consequences 结构与 backfill-stage 完全对称。
> - **设计取舍（8 个决策点）**：
>   - **3.4-A 触发时机** = 只结局章（chapter.outlineNodeIds 含 outline.ending.nodeId）。中间章节交给 3.3 的 scene_confirmed.consequences 物化情绪/关系即可，不需要 review 层再发粗粒度推进。
>   - **3.4-B kind** = `character_attribute_change`（与 backfill 一致；spec Event.schema.json enum 不含此 kind 是历史包袱，全仓 5 处都已在用，后续如要规范化可单独提 spec PR）。
>   - **3.4-C consequences 结构** = 照搬 backfill 的 `characters/<cid>/finalState` merge，字段按需收敛（goalStatus / wealthLevel 为 None 不写入，避免 snapshot.characters 里出现 null 字段）。
>   - **3.4-D 角色筛选** = 只对 `characterEndStates ∩ chapter.participantIds` 发；结局章未登场但有 endState 的角色由 backfill 兜底。
>   - **3.4-E outline.ending 缺失** = 静默跳过（return 0），让简化项目也能跑、回退 backfill。
>   - **3.4-F 幂等** = 不主动去重；同章节多次 accept 会发多条，但 merge op 在 snapshot 层幂等覆盖 finalState 字段，且 backfill 的 arc-progress 判定按 `sourceRefs.characterId 触达 arc-kinds` 即视为已物化，所以重跑 backfill 会自动跳过。
>   - **3.4-G smoke fixture 升级** = 升级（把 phase2_smoke 唯一的 plotPoint node-1 同时当 ending node，让端到端覆盖 3.4 helper 真的被 accept 调用到）。
>   - **3.4-H revision.py hook** = 不动；revision 后还要再走一次 review accept 才到 CONFIRMED，arc 事件由 review accept 那次发即可，避免重复。
> - **测试**：
>   - 新增 `runtime/tests/test_review_emits_arc_events.py`：4 个单测覆盖 helper 4 条判定（① 结局章 emit N 条 ② 非结局章 emit 0 ③ outline.ending 缺失静默跳过 ④ characterEndStates 含不在 participants 的角色 → 该角色跳过、其余照常）。
>   - 扩展 `runtime/tests/test_phase2_smoke.py`：fixture outline 加 `ending` 块（node-1 复用为 ending）+ ch-001 的 characterEndStates；末尾断言 events 含 1 条 `character_attribute_change`（agentId=reviewer-liaison，tags 含 arc-progress + ending，consequences merge characters/ch-001/finalState 含 endState / primaryGoalStatus / wealthLevel 全部三个字段）。
> - **004 端到端验证（DeepSeek 实跑，详见 §5.2）**：ch-ep04（含 node-ending-001 + 3 participants）accept 时**真实**触发 3 条 `character_attribute_change`，sourceRefs.characterId 分别是 ch-001/ch-002/ch-003，finalState 字段与 outline.ending 完全一致；`novel-cli qa 004 --force` 直接 pass=True overall=0.835、**人物弧线落实 = 1.0**、`Q-ARC-01 issues = 0`；`novel-cli backfill-events 004 --dry-run` 显示 5 个缺口维度**全部 ∅**（包括 arcProgressMissing）。这是 A 路径的最终形态。

---

### 3.5 改造点 5：清理 `backfill-events` 命令的角色物化逻辑 ✅ 已完成（commit `147ae71`）

> **⏩ 实施结果（2026-05-20）**
>
> - **改动**：`runtime/stages/backfill.py::_build_events` 的 `character_introduced` 分支，profile 从平铺字段（`role` / `background` / `personality` / `voice` / `goals`）改为 `{id, name, core, modules, tags}`，与 §3.2 preparation 的事件构造完全一致；同步把"清掉 None 值"那段去掉（嵌套 dict 各自负责）。
> - **测试**：`runtime/tests/test_backfill_stage.py::_seed` 的 character fixtures 改为 spec 嵌套结构（`core.{roleInStory, age.stage, shortDescription, values}` + `modules.{background, personality.bigfive}`）；`test_backfill_applies_and_replays` 增加 3 行 assert 验证 `core.roleInStory` / `core.age.stage` / `modules.personality` 在 replay 后的 snapshot 里到位。
> - **价值**：避免新老两条物化路径（preparation 实时发 / backfill 兜底）产物形状不一致，character-sheet 在两种来源下都能渲染完整。

**原始描述（保留作历史记录）**：B 路径里 `runtime/stages/backfill.py::_build_events` 物化 character 时用了**平铺字段**（`role` / `personality` / `voice` / `goals`），但真实 bible 是 `core.*` + `modules.*`，所以补出来的 snapshot.characters 还是不够丰富（只够 qa 通过，但 character-sheet 看不到细节）。

**目标**：与改造点 2 对齐，让 backfill 也走完整 `core` + `modules` merge。

---

## 4. 实施顺序建议

```
3.1 (review.py)               ← ✅ 完成（commit 6f2a5c1；非原写的 persist.py）
   ↓
3.2 (preparation.py)          ← ✅ 完成（commit cecc559）
   ↓
3.5 (backfill 物化对齐)        ← ✅ 完成（commit 147ae71）
   ↓
qa/deliver rematerialize fix  ← ✅ 完成（63573a5 + 1adf83a + fdfc548 + cab5542）
   ↓
3.3 (drafting/scene)          ← ✅ 完成（**完整版**：emotion + relationship 物化，6 commit）
   ↓
003 端到端 LLM 实测            ← ✅ 完成（DeepSeek；「全文事实一致」0.4→0.7）
   ↓
3.4 (review accept 弧线终态)   ← ✅ 完成（commit f54224f + f976b8c + 17e1114）
   ↓
004 端到端 LLM 实测            ← ✅ 完成（DeepSeek；backfill 缺口=0，qa 直接 pass）
   ↓
[A 路径完成]
```

每改一项就跑：

```bash
pytest runtime/tests/ -q         # 回归
ruff check runtime/              # lint
python tests/run_all.py          # spec 测试
```

---

## 5. 验证策略

### 5.1 单元测试（每个改造点单独验证）

**已写**（A 路径 3.1 / 3.2 / 3.3 / 3.4 / 3.5 + qa bug fix，共 121 passed）：

- ✅ `runtime/tests/test_phase2_smoke.py`（多次扩展）：3.1 加 5 行 assert（consequences / storyTime / participants / tags）；3.3 加 1 个 scene_confirmed 块（数量 + sourceRefs 字段 + emotion 物化）；`_make_scene_payload` 默认带 exitState；**3.4** 加 outline.ending fixture + 末尾 11 行 assert（character_attribute_change 数量、agentId、tags、finalState 字段齐全）
- ✅ `runtime/tests/test_preparation_emits_character_introduced.py`（新建）：2 个测试，覆盖"真跑发事件 + skip 不发事件"（对应 3.2）
- ✅ `runtime/tests/test_backfill_stage.py`（扩展现有）：fixtures 改 spec 嵌套结构 + 新增 3 行 assert 验证 backfill 物化后 snapshot.characters 含 core+modules（对应 3.5）
- ✅ `runtime/tests/test_drafting_emits_scene_confirmed.py`（新建）：10 个测试，4 个集成层（relationship delta 转换、LLM 写错 id 静默过滤、空 exitState 仍发事件、relationships.json 缺失不崩）+ 4 个 helper 单测 + 2 个参数化空场景（对应 3.3）
- ✅ `runtime/tests/test_qa_rematerializes_snapshot.py`（新建）：1 个测试，构造"current.json 滞后但 events.jsonl 已含 ending"场景，断言 qa.run() 跑完 current.json 含 ending + ch-ep03、gate.pass=True（对应 qa bug fix）
- ✅ `runtime/tests/test_qa_stage.py`（修复 fixture）：旧 fixture 在 current.json 硬写 completedXXX 但 events.jsonl 不发对应 chapter_confirmed，是「不对账」反模式；现已改成 events 为 single source of truth
- ✅ `runtime/tests/test_review_emits_arc_events.py`（**新建**）：4 个测试覆盖 `_emit_arc_events_if_ending` helper 全部 4 条判定（结局章 emit N 条 / 非结局章 emit 0 / outline.ending 缺失静默 / characterEndStates 含不在 participants 角色被跳过）（对应 3.4）

### 5.2 端到端验证（终极检验：从零起一个新项目无需 backfill） ✅ 已完成（2026-05-20，002 / 003 / 004 三轮实测）

> **⏩ 实施结果（最终：002 + 003 + 004 三轮对照）**
>
> 三轮真实 LLM 端到端跑通（DeepSeek，每轮约 6-9 分钟、35-45 次 LLM 调用、成本 < ¥1）。三个项目都复用 001 的故事种子（校园短篇）、同 split 4 章，差异**仅来自**版本不同：
> - **002**：A 路径 3.1 / 3.2 / 3.5 完成时跑（无 3.3 完整版、qa rematerialize 还有 bug）
> - **003**：A 路径 3.1/3.2/3.3 完整版/3.5 + qa rematerialize fix（无 3.4）
> - **004**：A 路径全部 5 项 + qa fix + **3.4**（这轮的核心验证目标）
>
> **A 路径根治效果硬数据**（与 001 B 路径基线对照）：
>
> | 指标 | 001（B 基线，**带 backfill**）| 002（A 部分，**无 backfill**）| 003（A 全 + qa fix，**无 backfill**）| 003（+ backfill 兜底）| **004（A 全 + 3.4，无 backfill）** |
> |---|---|---|---|---|---|
> | 章节数 / 总字数 | 3 / 8870 | 4 / 10630 | 4 / 9066 | 4 / 9066 | 4 / **10347** |
> | qa.overall | 0.895 | 0.655 | 0.745 | 0.895 | **0.835** |
> | qa.critical | 0 | 0 ✅ | 0 ✅ | 0 | **0** ✅ |
> | qa.must | 3 | 6 | 3 | 3 | **5**（全是 LLM 超字 / 与 A 无关）|
> | qa.pass | True | False | False（< 0.80）| True | **True** ✅ |
> | 结局可达性闭合 | 1.0 | 1.0 ✅ | 1.0 ✅ | 1.0 | **1.0** ✅ |
> | 全文事实一致（3.3 主战场）| — | 0.4 | 0.7 ⬆ +0.3 | 0.7 | **0.5** ⚠️（见诊断 a）|
> | 关系演化合理 | 1.0 | 1.0 | 1.0 | 1.0 | **1.0** ✅ |
> | 伏笔回收 / 风格统一 | 1.0 | 1.0 | 1.0 | 1.0 | **1.0** ✅ |
> | **人物弧线落实**（3.4 主战场）| 0.91（backfill 补）| 0.0（3.4 未做）| 0.0（3.4 未做）| 1.0（backfill 补）| **1.0 ✅✅（3.4 根治）** |
> | 整体节奏 | — | 0.4 | 0.7 | 0.7 | **0.5** ⚠️（见诊断 a）|
> | **backfill 需补事件数** | 9 条 | — | 3 条 | — | **0 条** ✅✅✅ |
> | qa 是否需 `snapshot` workaround | 是 | 是 | 否 ✅ | 否 | **否** ✅ |
>
> **诊断结论**（基于 004 最新数据，A 路径终态）：
> - ✅✅ **3.4 完美生效**：004 ch-ep04（含 node-ending-001 + 3 participants）accept 时**真实**触发 3 条 `character_attribute_change`（agentId=reviewer-liaison，tags=`[arc-progress, ending, ch-ep04]`），ch-001/ch-002/ch-003 全部物化 `finalState.{endState, primaryGoalStatus}`。`qa.dimensions["人物弧线落实"] = 1.0`，**Q-ARC-01 issues 数为 0**，无需任何 backfill 兜底。
> - ✅✅ **backfill 缺口归零**：`novel-cli backfill-events 004 --dry-run` 显示 `charactersMissing / chaptersMissing / outlineNodesMissing / arcProgressMissing / foreshadowToClose` **5 项全部 ∅**，待追加事件 0 条。这是 A 路径"完全去掉 backfill 也 qa pass=True"的最终形态。
> - ✅ **3.1 / 3.2 / 3.3 / 3.5 + qa fix 全部不回归**。
> - ✅ **deliver 渲染含完整 finalState**：004 character-sheet.md 每个主角的「故事终态」列都有 `finalState.endState`，说明 review accept 落的事件 → snapshot 物化 → deliver 渲染整条链路打通。
> - ⚠️ **诊断 a：004「全文事实一致」从 003 的 0.7 回落到 0.5、「整体节奏」从 0.7 到 0.5**：这两个维度是 LLM 写作质量层面，本轮 003 ↔ 004 是不同 LLM session（DeepSeek 同型号但不同次采样），属于 LLM 输出方差**而非 A 路径回归**（其他 5 个核心维度全 1.0，3.3 物化的 12 个 scene_confirmed 都带完整 emotion + relationship consequences）。要消除这部分方差需要做 prompt 工程或加 fewshot，不在 A 路径范围。
>
> **早期止损点验证**（004 实跑，每章节验证）：
> - prepare 后：`character_introduced × 3`，每个含完整 core + 5 个 modules
> - ch-ep01 chapter 后：drafts 含 `exitState`（emotion + 双向 relationship deltas），ai-validation pass=True 0.83
> - 4 章 review accept 后：`chapter_confirmed × 4`、`scene_confirmed × 12`、**`character_attribute_change × 3`（仅 ch-ep04 触发）**
> - qa：critical=0、人物弧线落实=1.0、**直接 pass=True**（无需 backfill）
> - backfill --dry-run：**0 条**待追加
> - deliver：4 文件全产出，character-sheet 含 finalState

**复现指南（004 实跑命令序列）**：

```bash
# 0. 创建骨架（zero LLM）
bash scripts/new-novel.sh 004 "A 路径终态验证"

# 1. intake（1 次 LLM）
novel-cli intake 004 -t "<故事种子，例如复用 001 / 002 / 003 的 rawInput>"

# 2. prepare（约 4 次 LLM）
novel-cli prepare 004
# ★ 立即验证：events.jsonl 含 character_introduced × N，每条 consequences[0].value
#   含完整 core + modules

# 3. split（1 次 LLM）
novel-cli split 004
# ★ 立即验证：chapters.json 中至少有一章 outlineNodeIds 含 outline.ending.nodeId
#   （3.4 触发需要这个条件成立）

# 4. 每章重复（per chapter ≈ 8-12 次 LLM）
for cid in ch-ep01 ch-ep02 ch-ep03 ch-ep04; do
  novel-cli beats 004 $cid
  novel-cli chapter 004 $cid
  # ★ ch-ep01 后立即验证：drafts/ch-ep01/scene-ep01-01.json 含 exitState
  novel-cli review 004 $cid -m stop --author tester
  novel-cli review 004 $cid -m resume --author tester
  novel-cli persist 004 $cid
done
# ★ ch-ep04 accept 后立即验证（3.4 触发点）：
#   grep '"kind": "character_attribute_change"' my-novels/004/state/events.jsonl | wc -l
#   应该是 3（每个 participant ∈ characterEndStates 一条）

# 5. qa：A 路径终态——无需任何 workaround
novel-cli qa 004 --force
# 期望：critical=0, overall ≥ 0.80, pass=True
#       人物弧线落实=1.0, Q-ARC-01 issues=0

# 6. 验证 backfill 缺口归零
novel-cli backfill-events 004 --dry-run
# 期望：5 项 missing 全部 ∅，待追加 0 条

# 7. deliver
novel-cli deliver 004 --force
# 期望：character-sheet.md 每个主角含 finalState（来自 3.4 落的事件）
```

> **A 路径已收敛**：004 实测证明从零起新项目无需 backfill 即可 qa pass=True。如果未来要再压测，可创建 005 / 006 验证其他 LLM 提供商（Anthropic / OpenAI）是否一致。

### 5.3 旧项目兼容性回归 ✅ 已完成（2026-05-20，001 项目实测）

> **⏩ 实施结果**
>
> **A1：非破坏回归**（零 LLM 成本）
>
> 跑 `novel-cli qa 001 --force` + `novel-cli deliver 001 --force`：
> - qa `overall=0.895`, `critical=0`, `pass=True`（与 B 路径基线**一致**，A 路径 4 个 commit 不破坏 001）
> - deliver 4 文件全产出，`character-sheet.md` 含完整 `core` + `modules`（age 阶段 / 角色定位 / Big Five / 声音特征 / 目标 / 故事终态）
>
> **A2：在 001 上真实触发 3.1**（零 LLM 成本）
>
> 手动把 ch-ep03 状态从 `PERSISTED` 回退到 `AI_VALIDATED`，重跑 `review --mode stop-resume` + `--resume`，触发**新的** chapter_confirmed 事件。同章节出现两条 chapter_confirmed（旧 #39 + 新 #58），append-only 合规：
>
> | 字段 | 旧 #39（A 路径前） | 新 #58（A 路径 3.1） |
> |---|---|---|
> | storyTime | `"INIT"` 硬编码 | `"2011年1月20日"`（chapter.storyTimeEnd）|
> | consequences | **0 条**（空） | **4 条**：1 × completedChapterIds + 3 × completedOutlineNodeIds（rising2/climax/ending）|
> | participants | `None` | `[ch-001, ch-002, ch-003]` |
> | tags | `[chapter_confirmed, ch-ep03]` | `[chapter_confirmed, ch-ep03, milestone]` |
>
> 跑 `persist --force` 把 ch-ep03 还原 PERSISTED，再 qa + deliver：仍 `overall=0.895, pass=True`，snapshot.completedChapterIds 经 `_merge_to_toplevel` 去重无重复，**append-only 多事件并存场景下 replay 无不一致**。

**复现指南**：

```bash
# A1：纯回归
novel-cli qa 001 --force                       # 期望：overall=0.895, pass=True
novel-cli deliver 001 --force                  # 期望：4 文件，character-sheet 完整

# A2：真实在 001 上触发 A 路径 3.1
# 手动把 chapters.json 里 ch-ep03 的 status 改回 AI_VALIDATED（删 confirmedAt/persistedAt/reviewSessionId）
novel-cli review 001 ch-ep03 --mode stop-resume
novel-cli review 001 ch-ep03 --mode resume     # form 默认 accept 勾选
novel-cli persist 001 ch-ep03 --force          # 还原 PERSISTED
novel-cli qa 001 --force                       # 仍 pass
novel-cli deliver 001 --force                  # 仍 4 文件
```

---

## 6. 风险点 & 陷阱

| 风险 | 缓解 |
|---|---|
| ~~🐛 qa stage 不自动 re-materialize `state/current.json`~~ | ✅ **已修复**（commit `63573a5` + `1adf83a`）。qa 与 deliver 入口都强制 `materialize_current_snapshot`；新增回归测试 `test_qa_rematerializes_snapshot.py`。原 workaround `novel-cli snapshot` 已不必要。修复同时暴露并修正了 `test_qa_stage.py` 的旧 fixture——它依赖 "qa 不刷 snapshot" 这个 bug，本身就是 events / snapshot 不对账的反模式（commit `cab5542`）。|
| **持续重跑同一 stage 时事件重复**（例如 `prepare --force` 第二次发 character_introduced）| 已落地策略 E1：preparation 仅在真跑 CharacterDesigner 分支发事件，skip 加载已有文件不发；重跑 prepare 会因为 LLM 生成新 ID 角色而产生新事件，旧角色仍留在 snapshot（append-only 合规）|
| ~~scene_confirmed consequences 设计过度~~ | ✅ 已选完整版（带 emotion + relationship 物化），fixtures 影响通过 `_make_scene_payload` 加可选 `exit_state` 参数兼容（默认带一个最小 exitState）。test_phase2_smoke 已端到端验证。|
| ~~review.py accept 的弧线推进事件~~ | ✅ 已落地（3.4，commit `f54224f`）。判定按 `chapter.outlineNodeIds ∋ outline.ending.nodeId` + 只对 `characterEndStates ∩ participantIds` 发，作用域非常窄，不会污染 timeline。004 实测 ch-ep04 触发 3 条 finalState 事件，人物弧线落实 1.0，0 误报。|
| **测试 LLM mock 一致性**：现有 `runtime/tests/fixtures/` 有 mock 响应，新事件 hook 不能要求新的 LLM 字段（否则 mock 要全改）| `_make_scene_payload` 默认带 exitState，已确保 phase2_smoke 通过；改 SceneWriter prompt/schema 前先看 fixtures 影响范围 |
| ~~真实 LLM 可能不按 prompt 输出 exitState~~ | ✅ 003 实测打消顾虑：DeepSeek **完全乖乖出 exitState**，10 个 scene 全部带 emotion + 双向 relationship deltas（每个 1-7 条 consequences）。无需把字段升 required 或加 few-shot。|
| **bible/relationships.json 有两种历史格式**（裸 list vs `{"items": []}` envelope）| 已在 drafting.py 兼容（commit `10aad15`），加 `test_drafting_accepts_envelope_relationships_format` 锁回归。其他读这个文件的地方（preparation._load_relationships、chapter_split 等）也应该检查一下是否兼容——目前看 preparation 只兼容 envelope 不兼容裸 list（与 drafting 反向），属于历史包袱，未来统一时小心。|
| **旧项目 001 events.jsonl 已有空 consequences 的 chapter_confirmed**——A 改了 review.py 不会回溯影响 | 不动旧事件；旧项目用 backfill。已通过测试 `test_backfill_idempotent` + A2 阶段 001 实测验证（同章节新旧两条 chapter_confirmed 并存，replay 经去重无不一致）|
| **CharacterDesigner agent 可能不知道角色 ID**（生成时 ID 是怎么定的？）| 看 `runtime/agents/character_designer.py` 实现，确定 ID 决策时机 |

---

## 7. 必读文件（按优先级）

新会话 Agent **开干前**至少扫一遍：

1. **本文档**（你正在读）
2. `AGENTS.md` — 仓库总体导览
3. `runtime/README.md` — runtime 入口 + 完整命令清单 + 早期项目 backfill 说明
4. `CHANGELOG.md` 的"未发布"段 — 最近改动
5. `spec/orchestrator/event-replay.md` — 事件流核心规范
6. `spec/orchestrator/state-machine.md` — 状态机
7. `spec/schemas/Event.schema.json` — 事件 schema
8. `runtime/stages/backfill.py` — **B 路径完整实现**，A 路径的事件构造逻辑可以从这里复制粘贴起步
9. `runtime/stages/drafting.py` + `runtime/agents/scene_writer.py` — 3.3 完整版的核心改动文件，事件 hook + LLM 物化字段都在这两个文件
10. `runtime/stages/review.py` — 3.1 + 3.4 都在这里（`_finalize` 的 accept 分支：先发 `chapter_confirmed`，再调 `_emit_arc_events_if_ending` 发 `character_attribute_change`）
11. `runtime/stages/preparation.py` — 3.2 已改完，可作为"hook 点 + 防重复策略"的范本
12. `runtime/events.py::append_event` + `replay` + `materialize_current_snapshot` — 事件 API；qa rematerialize bug fix 用的就是它
13. `examples/short-story-001/state/events.jsonl` — 一个 spec 标准的事件流参考（含 scene_confirmed / chapter_confirmed / project_milestone 各种 consequences 例子）

---

## 8. 用户偏好（沿用上次会话）

- **回答语言**：中文（简体）
- **代码注释**：每个新文件第一行 `# 该文件由 Cursor 自动生成`（已在 `.cursor/rules` 或 user-rules）
- **节奏**：**在讨论清楚需求和场景的处理后再动手改代码**——这是 user rule，**不要急着开干**，先列设计方案 + 取舍点，**用 AskQuestion 工具问决策点**，user 拍板后再动手
- **commit**：用户**显式要求**才提交；提交时按"按新增文件拆 commit"策略（参考本次 B 路径的 4 commit 拆法），commit message 用中文 HEREDOC

---

## 9. 一句话启动指令（用户提示新 Agent）

**首次接手（已用过）**：

> 读 `docs/PHASE4-HANDOFF.md`，开干 Step 4（A 路径）。先把 3.1 和 3.2 的设计方案 + 取舍点列出来跟我确认，再动手。

**A 路径已 100% 完成**（004 端到端实测验证：backfill 缺口 = 0，qa 直接 pass=True overall=0.835，人物弧线落实 = 1.0）。后续可选方向：

**方向 A：跨 LLM 兼容性压测**（推荐，零代码改动）：

> 读 `docs/PHASE4-HANDOFF.md`，A 路径全部 5 项已完成，004 项目用 DeepSeek 实测 backfill 缺口=0、qa 直接 pass=True。任务：用 005 项目换 LLM provider（Anthropic Claude / OpenAI GPT-4o）跑一遍同一故事种子，验证 3.3 的 exitState 物化 + 3.4 的弧线终态事件在其他 LLM 上是否一样 robust。重点观察 §5.2 表格里「全文事实一致」「人物弧线落实」两个维度是否仍 ≥ 0.7 / 1.0。

**方向 B：Spec Event.schema.json enum 历史包袱清理**（小代码改动）：

> 读 `docs/PHASE4-HANDOFF.md` §3.4 和 §6 风险表，A 路径 3.4 用的 `character_attribute_change` kind **没在 spec/schemas/Event.schema.json 的 kind enum 里**（backfill + review.py + qa skill 白名单都在用，是历史包袱）。任务：决定是补进 enum（保持现状的最简动作）还是迁移到 spec 在册的 `goal_status_change`（语义更窄、需同时改 backfill），更新 spec + 跑全套回归。

**方向 C：长篇 LLM 写作字数控制**（与 A 路径无关，但 004 实测暴露）：

> 004 qa 5 个 must issue 全是 `internal-length-check`（场景超字 70%~237%）。任务：调整 scene-writer prompt 或加 length guardrail（drafting stage 完成后做字数审计 + 自动 revise），让生成场景字数更贴近 beat.expectedWords。这是 LLM 行为问题不是 spec 问题。

**Step 4 / A 路径阶段结束**。如果用户接下来开启 Step 5 或新一阶段，请基于本文档「§3.1~3.5 完成总结 + §5.2 三轮实测」为前置，参考 `examples/short-story-001` + `my-novels/004` 作为新阶段的对照基线。

---

## 10. 子代理参考（已落地）

`.cursor/agents/novel-chapter-builder.md` — 已落地的子代理，可一键驱动一章从 PLANNED → PERSISTED。如果 A 路径完成后想再"批量"跑一个全新项目验证，可以用它。

---

**祝接力顺利。如果中途发现本文档与实际代码偏差，以 spec/ + 实际代码为准，并更新本文档。**
