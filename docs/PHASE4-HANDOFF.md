# 该文件由 Cursor 自动生成
# Phase 4 / Step 4（A 路径）交接文档

> **目标读者**：新会话窗口接手本仓库的 AI Agent / 开发者
> **创建时间**：2026-05-19
> **最近更新**：2026-05-20（A 路径 3.1 / 3.2 / 3.5 完成；3.3 / 3.4 待续）
> **B 路径基线 commit**：`5b04163`
> **A 路径当前 HEAD**：`147ae71`

本文档让新会话的 Agent **不用追问历史**就能直接接手剩余的 Step 4 改造（A 路径中 3.3 / 3.4 推荐项 + §5.2 端到端验证）。

---

## A 路径进度速览（2026-05-20）

| 改造点 | 状态 | commit |
|---|---|---|
| 3.1 chapter_confirmed 带 consequences | ✅ 完成（实际位置在 `review.py`，非本文档原写的 `persist.py`，见 §3.1 实施结果框）| `6f2a5c1` |
| 3.2 preparation 发 `character_introduced` | ✅ 完成 | `cecc559` |
| 3.5 backfill 物化对齐 `core` + `modules` | ✅ 完成 | `147ae71` |
| 3.3 drafting / scene_writer 发 `scene_confirmed` | 🟡 未做（推荐做的最低限度） | — |
| 3.4 review accept / revision 发弧线推进事件 | 🟡 未做（可选，建议保留 backfill 兜底） | — |
| §5.2 端到端验证（从零起新项目无需 backfill）| 🟡 未做（需真实 LLM 或大量 mock 投入） | — |

剩余工作详见 §3.3 / §3.4 / §5.2，建议下一会话从 3.3 起手。

---

## 0. 三句话背景

1. 本仓库是 **AI 可调用的、多用户的中文小说写作模板 + Python CLI（`novel-cli`）**，把"立项 → 章纲 → 节拍 → 草稿 → AI 校验 → 人工 review → 修订 → 落盘 → 全文终审 → 交付"的完整流水线做成可复用模板。
2. **Phase 1（preparation）→ Phase 2（chapter pipeline）→ Phase 3（qa + deliver）** 都已实现并测试通过；最近一次会话完成了 **B 路径**：一次性补救工具 `novel-cli backfill-events`，把早期项目缺失的元数据事件补齐，让 001 项目能跑通 qa+deliver。
3. **A 路径已部分完成**：改造 runtime 各 stage，让**未来新项目**在跑 `preparation` / `review accept` 等阶段时**自动**在 `events.jsonl` 写入正确的元数据事件。**最高价值的 3 处已根治**（preparation 发 `character_introduced`；review accept 的 `chapter_confirmed` 带完整 consequences；backfill 物化对齐到 spec 嵌套结构）；剩 3.3 `scene_confirmed` 与 3.4 弧线推进事件待续会话处理，旧项目继续走 `backfill-events` 兜底。

---

## 1. 当前仓库状态（截至 A 路径 HEAD `147ae71`）

### 1.1 git 史

```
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

- `pytest runtime/tests/ -q` → **105 passed**（B 路径基线 103 + A 路径 3.2 新增 2）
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
| **drafting.py / scene_writer 没发 `scene_confirmed`** | timeline 信息缺失，跨章 skill 拿不到弧线推进证据 | 🟡 仍欠（见 §3.3）|
| **review accept / revision 没发弧线推进事件** | `check_arc_progress_global` 拿不到数据 | 🟡 仍欠（见 §3.4）|

→ B 路径已通过 `backfill-events` 补救；A 路径已**根治前三项**；后两项继续走 backfill 兜底，或由下一会话推进。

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

### 3.3 改造点 3：`runtime/stages/drafting.py` 或 `runtime/agents/scene_writer.py` 🟡 推荐做

**当前问题**：每个 scene 写完只产 `drafts/<ch>/scene-XXX.draft.md`，没有 `scene_confirmed` 事件。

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
3.1 (review.py)           ← ✅ 完成（2026-05-20，commit 6f2a5c1；非原写的 persist.py）
   ↓
3.2 (preparation.py)      ← ✅ 完成（commit cecc559）
   ↓
3.5 (backfill 物化对齐)    ← ✅ 完成（commit 147ae71）
   ↓
3.3 (drafting/scene)      ← 🟡 下一会话推荐起手；最低限度先发空 consequences
   ↓
3.4 (review/revision)     ← 🟡 难抽象，可选；做不动就保留 backfill 兜底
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

**已写**（A 路径 3.1 / 3.2 / 3.5）：

- ✅ `runtime/tests/test_phase2_smoke.py`（扩展现有）：在已有的 chapter_confirmed assert 之后，新增 5 行 assert 验证 consequences / storyTime / participants / tags 全部到位（对应 3.1）
- ✅ `runtime/tests/test_preparation_emits_character_introduced.py`（新建）：2 个测试，覆盖"真跑发事件 + skip 不发事件"（对应 3.2）
- ✅ `runtime/tests/test_backfill_stage.py`（扩展现有）：fixtures 改 spec 嵌套结构 + 新增 3 行 assert 验证 backfill 物化后 snapshot.characters 含 core+modules（对应 3.5）

**下一会话要写**（A 路径 3.3 / 3.4）：

- `test_drafting_emits_scene_confirmed.py`：draft 后断言 events 含 `scene_confirmed` × scene 数
- （3.4 做了再说）`test_review_accept_emits_arc_events.py`：accept 结局章节后断言含 `goal_status_change` / `character_attribute_change`

### 5.2 端到端验证（终极检验：从零起一个新项目无需 backfill）

```bash
# 1. 起一个新项目
novel-cli init my-novels/002 --title "test-A路径" --setup ...

# 2. 跑完整流水线（无 backfill-events）
novel-cli prepare 002
novel-cli split 002
novel-cli beats 002 ch-ep01
novel-cli draft 002 ch-ep01
novel-cli validate-chapter 002 ch-ep01
novel-cli review 002 ch-ep01 --mode editor --accept   # 或 stop-resume
novel-cli persist 002 ch-ep01
# 重复 ch-ep02 / ch-ep03 ...

# 3. **关键**：不跑 backfill-events，直接 qa
novel-cli qa 002 --force
# 期望：overall ≥ 0.80, critical=0, pass=True

# 4. deliver
novel-cli deliver 002
# 期望：4 文件全产出，character-sheet 含完整 core/modules 信息
```

如果 qa 仍报缺数据 → 检查 3.4（弧线推进事件）有没有缺失。

### 5.3 旧项目兼容性回归

```bash
# 001 项目已经 backfill 过了，跑 qa 应该仍然 pass
novel-cli qa 001 --force
# 期望：仍然 overall=0.895, pass=True（不能因为 replay/event 改动而退化）
```

---

## 6. 风险点 & 陷阱

| 风险 | 缓解 |
|---|---|
| **持续重跑同一 stage 时事件重复**（例如 `prepare --force` 第二次发 character_introduced）| `append_event` 之前先 query events.jsonl 看是否已存在；或允许重复（merge op 幂等）|
| **scene_confirmed consequences 设计过度**——LLM 输出 schema 改太多可能影响 Phase 2 已有的稳定性 | 先做"最低限度空 consequences"，确认稳定再加 emotion 物化 |
| **review.py accept 的弧线推进事件**——逻辑抽象难，错发会污染 timeline | 建议先跳过 3.4，让 backfill 兜底；只做 3.1-3.3 |
| **测试 LLM mock 一致性**：现有 `runtime/tests/fixtures/` 有 mock 响应，新事件 hook 不能要求新的 LLM 字段（否则 mock 要全改）| 改 SceneWriter prompt/schema 前先看 fixtures 影响范围 |
| **旧项目 001 events.jsonl 已有空 consequences 的 chapter_confirmed**——A 改了 persist 不会回溯影响 | 不动旧事件；旧项目用 backfill。已通过测试 `test_backfill_idempotent` 验证 |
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
9. `runtime/stages/persist.py` — 第一个要改的文件
10. `runtime/stages/preparation.py` + `runtime/agents/character_designer.py` — 第二个要改的文件
11. `runtime/events.py::append_event` + `replay` — 事件 API
12. `examples/short-story-001/state/events.jsonl` — 一个 spec 标准的事件流参考（含 scene_confirmed / chapter_confirmed / project_milestone 各种 consequences 例子）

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

**接续 3.3 / 3.4（推荐）**：

> 读 `docs/PHASE4-HANDOFF.md`，A 路径 3.1 / 3.2 / 3.5 已完成（HEAD `147ae71`），接着干 3.3（drafting 发 scene_confirmed）。先扫 `runtime/stages/drafting.py` + `runtime/agents/scene_writer.py` + `runtime/tests/fixtures/`，把"最低限度空 consequences scene_confirmed" 与"完整 emotion 物化"两种方案的取舍点列出来跟我确认，再动手。

---

## 10. 子代理参考（已落地）

`.cursor/agents/novel-chapter-builder.md` — 已落地的子代理，可一键驱动一章从 PLANNED → PERSISTED。如果 A 路径完成后想再"批量"跑一个全新项目验证，可以用它。

---

**祝接力顺利。如果中途发现本文档与实际代码偏差，以 spec/ + 实际代码为准，并更新本文档。**
