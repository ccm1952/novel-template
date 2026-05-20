# 该文件由 Cursor 自动生成
# Phase 4 / Step 4（A 路径）交接文档

> **目标读者**：新会话窗口接手本仓库的 AI Agent / 开发者
> **创建时间**：2026-05-19
> **最近更新**：2026-05-20（qa rematerialize bug 已修；A 路径 3.3 完整版完成；003 端到端实测完成；3.4 仍待续）
> **B 路径基线 commit**：`5b04163`
> **A 路径当前 HEAD**：`10aad15`（含 qa bug fix + 3.3 完整版 + 003 实测 hotfix）

本文档让新会话的 Agent **不用追问历史**就能直接接手剩余的 Step 4 改造（A 路径中仅剩 3.4 弧线推进事件）。

---

## A 路径进度速览（2026-05-20）

| 改造点 | 状态 | commit / 验证 |
|---|---|---|
| 3.1 chapter_confirmed 带 consequences | ✅ 完成（实际位置在 `review.py`，非本文档原写的 `persist.py`，见 §3.1 实施结果框）| `6f2a5c1` |
| 3.2 preparation 发 `character_introduced` | ✅ 完成 | `cecc559` |
| 3.5 backfill 物化对齐 `core` + `modules` | ✅ 完成 | `147ae71` |
| 🐛 qa / deliver 不自动 re-materialize snapshot | ✅ **已修复**（顺手带上 deliver；新增 1 个回归测试 + 修旧 fixture）| `63573a5` / `1adf83a` / `fdfc548` / `cab5542` |
| **3.3 drafting 发 scene_confirmed**（完整版，含 emotion + relationship 物化）| ✅ **完成** | `600a8ee`（schema）+ `41c4140`（prompt）+ `5dde230`（agent）+ `80db002`（drafting）+ `8dc6df0`（unit test）+ `af19e5f`（smoke 扩展）|
| §5.2 端到端验证（从零起新项目无需 backfill）| ✅ **完成（002 + 003 双实测）**：003 在 3.3 完整版下「全文事实一致」**0.4 → 0.7**（+0.3）；backfill 缺口从 9 → 3（剩 100% 是 3.4 arc 推进）；qa rematerialize fix 生效，全程**无需** `novel-cli snapshot` workaround | DeepSeek 实跑 |
| §5.3 旧项目兼容性回归 | ✅ 完成（001 项目实测，A1+A2 阶段）| 详见 §5.3 |
| 3.4 review accept / revision 发弧线推进事件 | 🟡 未做（002 实测显示这是 qa "人物弧线落实" 维度低分主因；做了之后新项目就能完全不用 backfill）| — |

剩余工作只有 §3.4 一项。建议下一会话先跑一次 003 项目（或重跑 002）验证 3.3 完整版的效果，确认 qa "全文事实一致" 维度从 0.4 提升，再决定是否继续做 3.4。

---

## 0. 三句话背景

1. 本仓库是 **AI 可调用的、多用户的中文小说写作模板 + Python CLI（`novel-cli`）**，把"立项 → 章纲 → 节拍 → 草稿 → AI 校验 → 人工 review → 修订 → 落盘 → 全文终审 → 交付"的完整流水线做成可复用模板。
2. **Phase 1（preparation）→ Phase 2（chapter pipeline）→ Phase 3（qa + deliver）** 都已实现并测试通过；最近一次会话完成了 **B 路径**：一次性补救工具 `novel-cli backfill-events`，把早期项目缺失的元数据事件补齐，让 001 项目能跑通 qa+deliver。
3. **A 路径几乎全部完成**：改造 runtime 各 stage，让**未来新项目**在跑 `preparation` / `drafting` / `review accept` 等阶段时**自动**在 `events.jsonl` 写入正确的元数据事件。**已根治 4 处**（preparation 发 `character_introduced`、review accept 的 `chapter_confirmed` 带完整 consequences、drafting 发带 emotion + relationship 物化的 `scene_confirmed`、backfill 物化对齐 spec 嵌套结构），并修复了 qa / deliver 不自动 re-materialize snapshot 的 bug；只剩 3.4 弧线推进事件待续会话处理。旧项目仍可走 `backfill-events` 兜底。

---

## 1. 当前仓库状态（截至 A 路径 HEAD `10aad15`）

### 1.1 git 史

```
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

- `pytest runtime/tests/ -q` → **117 passed**（上次基线 105 + qa rematerialize 1 + drafting scene_confirmed 10 + envelope 兼容 1）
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
| **review accept / revision 没发弧线推进事件** | `check_arc_progress_global` 拿不到数据 | 🟡 仍欠（见 §3.4）|

→ B 路径已通过 `backfill-events` 补救；A 路径已**根治四项 + qa bug**；只剩 3.4 继续走 backfill 兜底，或由下一会话推进。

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

### 3.4 改造点 4：`runtime/stages/review.py` accept 步骤 + `runtime/stages/revision.py` 🟡 推荐做

**当前问题**：review accept / revision 时没产生弧线推进事件。如果 outline.ending 有 `characterEndStates`，但 drafting 阶段没碰到这些角色，`check_arc_progress_global` 就报警。

**目标改造**：在 review accept 时（章节 → CONFIRMED），按 chapter 的 outlineNodeIds 推断该章应该推进哪些角色弧线，append `character_attribute_change` 或 `goal_status_change`：

```python
# 在 review.py accept 分支里
for cid in chapter.get("participants") or []:
    # 找 outline.ending 是否对该角色有终态描述
    end_state = outline_end_states.get(cid)
    if not end_state:
        continue
    # 只在结局章节才发 goal_status_change（按 outlineNodeIds 含 ending 判断）
    if any(n.get("kind") == "ending" for n in resolved_outline_nodes):
        append_event(... kind="goal_status_change" ...)
```

**注意事项**：
- ⚠️ 这块抽象比较难——**建议先跳过**，先做 3.1+3.2+3.3，最后看是否还需要 review/revision 也发事件
- ⚠️ 不要在普通修订时发 goal_status_change，只在"对应 outline.ending 节点"的章节发
- 💡 替代方案：保留这个数据缺口，让 `backfill-events` 仍作为"最后一公里"的兜底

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
3.1 (review.py)               ← ✅ 完成（2026-05-20，commit 6f2a5c1；非原写的 persist.py）
   ↓
3.2 (preparation.py)          ← ✅ 完成（commit cecc559）
   ↓
3.5 (backfill 物化对齐)        ← ✅ 完成（commit 147ae71）
   ↓
qa/deliver rematerialize fix  ← ✅ 完成（commit 63573a5 + 1adf83a + fdfc548 + cab5542）
   ↓
3.3 (drafting/scene)          ← ✅ 完成（**完整版**：含 emotion + relationship 物化，6 commit 见 §3.3）
   ↓
003 端到端 LLM 实测            ← 🟡 下一会话推荐先做（验证 3.3 完整版降低 backfill 依赖）
   ↓
3.4 (review/revision)         ← 🟡 难抽象，可选；做不动就保留 backfill 兜底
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

**已写**（A 路径 3.1 / 3.2 / 3.3 / 3.5 + qa bug fix）：

- ✅ `runtime/tests/test_phase2_smoke.py`（扩展现有）：3.1 加 5 行 assert（consequences / storyTime / participants / tags）；3.3 加 1 个 scene_confirmed 块（数量 + sourceRefs 字段 + emotion 物化）；`_make_scene_payload` 默认带 exitState
- ✅ `runtime/tests/test_preparation_emits_character_introduced.py`（新建）：2 个测试，覆盖"真跑发事件 + skip 不发事件"（对应 3.2）
- ✅ `runtime/tests/test_backfill_stage.py`（扩展现有）：fixtures 改 spec 嵌套结构 + 新增 3 行 assert 验证 backfill 物化后 snapshot.characters 含 core+modules（对应 3.5）
- ✅ `runtime/tests/test_drafting_emits_scene_confirmed.py`（**新建**）：10 个测试，4 个集成层（relationship delta 转换、LLM 写错 id 静默过滤、空 exitState 仍发事件、relationships.json 缺失不崩）+ 4 个 helper 单测（空 / 全 0 / 只 note / note 透传）+ 2 个参数化空场景（对应 3.3）
- ✅ `runtime/tests/test_qa_rematerializes_snapshot.py`（**新建**）：1 个测试，构造"current.json 滞后但 events.jsonl 已含 ending"场景，断言 qa.run() 跑完 current.json 含 ending + ch-ep03、gate.pass=True（对应 qa bug fix）
- ✅ `runtime/tests/test_qa_stage.py`（修复 fixture）：旧 fixture 在 current.json 硬写 completedXXX 但 events.jsonl 不发对应 chapter_confirmed，是「不对账」反模式；现已改成 events 为 single source of truth

**下一会话要写**（A 路径 3.4，如果做的话）：

- `test_review_accept_emits_arc_events.py`：accept 结局章节后断言含 `goal_status_change` / `character_attribute_change`

### 5.2 端到端验证（终极检验：从零起一个新项目无需 backfill） ✅ 已完成（2026-05-20，002 + 003 双实测）

> **⏩ 实施结果（更新：002 + 003 双实测对照）**
>
> 两轮真实 LLM 端到端跑通（DeepSeek，每轮约 6-9 分钟、35-45 次 LLM 调用、成本 < ¥1）。两个项目都复用 001 的故事种子（校园短篇）、同 split 4 章，差异**仅来自**版本不同：
> - **002**：A 路径 3.1 / 3.2 / 3.5 完成时跑（无 3.3 完整版、qa rematerialize 还有 bug）
> - **003**：本轮跑（A 路径 3.1/3.2/3.3 完整版/3.5 全完成 + qa rematerialize bug 已修）
>
> **A 路径根治效果硬数据**（与 001 B 路径基线对照）：
>
> | 指标 | 001（B 基线，**带 backfill**）| 002（A 部分，**无 backfill**）| **003（A 全 + qa fix，无 backfill）** | 003（A 全 + backfill 兜底）|
> |---|---|---|---|---|
> | 章节数 / 总字数 | 3 / 8870 | 4 / 10630 | 4 / 9066 | 4 / 9066 |
> | qa.overall | 0.895 | 0.655 | **0.745** | **0.895** |
> | **qa.critical** | 0 | 0 ✅ | **0** ✅ | 0 |
> | qa.must | 3 | 6 | **3** | 3 |
> | qa.pass | True | False | False（< 0.80 阈值）| **True** |
> | 结局可达性闭合 | 1.0 | 1.0 ✅ | **1.0** ✅ | 1.0 |
> | **全文事实一致**（3.3 主战场）| — | 0.4 | **0.7** ⬆️ **+0.3** | 0.7 |
> | 关系演化合理 / 伏笔回收 / 风格统一 | 1.0 | 1.0 ✅ | **1.0** ✅ | 1.0 |
> | 人物弧线落实（3.4 主战场）| 0.91（backfill 补）| 0.0（3.4 未做）| 0.0（3.4 未做）| 1.0（backfill 补）|
> | 整体节奏 | — | 0.4 | **0.7** ⬆️ +0.3 | 0.7 |
> | **backfill 需补事件数** | 9 条 | — | **3 条**（100% arc 推进）| — |
> | qa 是否需 `snapshot` workaround | 是（手动）| **是**（手动）| **否** ✅（rematerialize fix 生效）| 否 |
>
> **诊断结论**（基于 003 最新数据）：
> - ✅ **3.3 完整版完美生效**：003 的「全文事实一致」从 002 的 0.4 提升到 0.7（+0.3）—— 这是 3.3 的核心证明。10 条 `scene_confirmed` 全部带 consequences（共 51 条：23 emotion merge + 28 relation_update），LLM **完全乖乖按 prompt 出 exitState**（双方向 relationship deltas、每场景 1-2 名角色 emotion；DeepSeek 没偷懒）。
> - ✅ **qa rematerialize fix 完美生效**：003 全程**无需** `novel-cli snapshot` workaround，直接 `qa --force` 就能拿到与最新 events.jsonl 对账的 snapshot。
> - ✅ **3.1 / 3.2 / 3.5 全部不回归**：003 的 backfill 诊断 `charactersMissing` / `chaptersMissing` / `outlineNodesMissing` / `foreshadowToClose` 全部 ∅。
> - 🟡 **003 仍未 pass 0.80 阈值**的剩余差距 100% 来自 **3.4 未做**（人物弧线落实 0.0）+ LLM 写作超字数（整体节奏 0.7，与 A 路径无关）。backfill 补 3 条 arc 推进事件后立即 pass=True overall=0.895。
> - 🎯 **故事 living state 已完整物化**：003 跑完 snapshot 中林晓最终情绪为「温暖、不舍、充满希望」（与 ch-ep04 结局贴合），4 条 relationship metrics 全部累积到合理终值（如 `rel-lin-to-su.trust=0.9`），character-sheet「故事终态」列读出完整数据。
>
> **本轮（003）新发现的 hotfix**（已修，commit `10aad15`）：
> - `bible/relationships.json` 有两种格式：preparation 真跑产出的 `{"items": [...]}` envelope vs examples/001 的顶层 `[...]` 裸 list。drafting.py 当时只兼容裸 list，遇到 envelope 时第一个元素是字符串 `"items"`，crash 在 `r.get("from")`。已修复 + 加单测 `test_drafting_accepts_envelope_relationships_format`。
>
> **早期止损点验证**（每章节验证、及时止损避免无效 LLM 投入）：
> - prepare 后：`character_introduced × 3`，每个含完整 core + 5 个 modules
> - ch-ep01 chapter 后：drafts 含 `exitState`（含 emotion + 双向 relationship deltas），events 含 `scene_confirmed.consequences` 非空（3 + 4 条物化）
> - ch-ep01 review accept 后：`chapter_confirmed.consequences` 含 3 条（completedChapterIds + 2 个 outline node），storyTime / participants / milestone tag 全到位
> - qa 后：critical=0、结局可达性闭合 1.0、全文事实一致 **0.7**（vs 002 的 0.4）

**复现指南（003 实跑命令序列）**：

```bash
# 0. 创建骨架（zero LLM）
bash scripts/new-novel.sh 003 "测试-A路径3.3完整版验证"

# 1. intake（1 次 LLM）
novel-cli intake 003 -t "<故事种子，例如复用 001 / 002 的 rawInput>"

# 2. prepare（4 次 LLM）
novel-cli prepare 003
# ★ 立即验证：events.jsonl 含 character_introduced × N，每条 consequences[0].value
#   含完整 core + modules（5 个：background/personality/appearance/speech/arc）

# 3. split（1 次 LLM）
novel-cli split 003

# 4. 每章重复（per chapter ≈ 8-12 次 LLM）
for cid in ch-ep01 ch-ep02 ch-ep03 ch-ep04; do
  novel-cli beats 003 $cid
  novel-cli chapter 003 $cid
  # ★ ch-ep01 后立即验证：drafts/ch-ep01/scene-ep01-01.json 含 exitState
  #   events.jsonl 含 scene_confirmed，consequences 非空
  novel-cli review 003 $cid --mode stop-resume
  novel-cli review 003 $cid --mode resume
  novel-cli persist 003 $cid
done

# 5. qa：本轮无需 snapshot workaround（qa rematerialize fix 已生效）
novel-cli qa 003 --force
# 期望：critical=0；overall ≈ 0.74（3.4 未做时）；
#       核心指标「全文事实一致」≈ 0.7（vs 002 的 0.4）

# 6. 若想 pass 0.80 阈值：backfill 补 arc 推进事件（仅剩这一类缺口）
novel-cli backfill-events 003
# 期望：仅补 ~3 条事件（arcProgressMissing），其他 missing 全为 ∅
novel-cli qa 003 --force                        # 约 0.895, pass=True
novel-cli deliver 003 --force                   # 4 文件全产出
```

> **目标读者注意**：003 已经证明 3.3 完整版生效。要让 A 路径"完全去掉 backfill 也 qa pass"的最终形态成立，必须做 §3.4（review accept 发弧线推进事件）。届时建议跑 004 项目重测。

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
| **review.py accept 的弧线推进事件**——逻辑抽象难，错发会污染 timeline | 建议先跳过 3.4，让 backfill 兜底；002 实测显示这是 qa "人物弧线落实" 0.0 的主因，但 backfill 可补到 0.92，未做 3.4 仍可生产可用 |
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
10. `runtime/stages/review.py` — 3.1 已改完；如要做 3.4，弧线推进事件也加在 accept 分支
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

**接续 3.4（推荐，剩 A 路径最后一项）**：

> 读 `docs/PHASE4-HANDOFF.md`，A 路径 3.1 / 3.2 / 3.3（完整版）/ 3.5 + qa rematerialize fix 全部完成，**003 端到端 LLM 实测也已完成**（详见 §5.2 对照表）：「全文事实一致」从 002 的 0.4 升到 0.7（+0.3），DeepSeek 完全乖乖出 exitState，3.3 完整版完美生效。剩余仅 3.4「人物弧线落实=0.0」一个缺口。
>
> 任务：做 §3.4（review accept / revision 发弧线推进事件），目标是让 004 项目跑完**完全不需要** backfill 也能 qa pass=True overall ≥ 0.80。
>
> 步骤：
> 1. 先扫 `runtime/stages/review.py`（accept 分支）+ `runtime/stages/revision.py` + `runtime/skills/cross_chapter.py::check_arc_progress_global`（看它需要什么样的事件），把方案 + 取舍点列出来跟我确认。重点：弧线推进事件的 hook 点（每章 vs 仅结局章？）、用什么 kind（`character_attribute_change` / `goal_status_change`？）、如何从 outline.ending.characterEndStates 推导 endState。
> 2. 实施 + 单元测试。
> 3. 用 004 项目重跑一次端到端验证，更新 §5.2 表格再加一列。期望 003 backfill 后 0.895 那个值在 004 上**无需** backfill 就达到。

---

## 10. 子代理参考（已落地）

`.cursor/agents/novel-chapter-builder.md` — 已落地的子代理，可一键驱动一章从 PLANNED → PERSISTED。如果 A 路径完成后想再"批量"跑一个全新项目验证，可以用它。

---

**祝接力顺利。如果中途发现本文档与实际代码偏差，以 spec/ + 实际代码为准，并更新本文档。**
