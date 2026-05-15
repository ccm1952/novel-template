# 事件重放与世界快照

本节规范 `state/events.jsonl` 的物化模型与 `WorldSnapshot` 的重建算法。任何编排器实现都必须遵守，否则 I-O2（快照可还原）不变量将被破坏。

---

## 1. 事件追加协议

### 1.1 写入路径

- 仅追加到 `state/events.jsonl`，从不修改、不删除已有行。
- 每行一个合法 JSON 对象，无尾随空格。
- 行尾换行符为 `\n`（即便 Windows 环境也是 `\n`）。

### 1.2 写入步骤（必须原子）

```
1. acquire(write_lock_file)
2. seq = scan_max_real_index(events.jsonl) + 1
3. event["realIndex"] = seq
4. event["recordedAt"] = clock_iso()
5. tmp = events.jsonl + ".tmp"
6. append event to tmp（如先 cp events.jsonl 到 tmp 再 append）
7. fsync(tmp)
8. rename(tmp, events.jsonl)     # 原子
9. release(write_lock_file)
```

简化实现可以直接 `append + fsync`，但**不要省略 fsync**——崩溃后 events.jsonl 必须仍可解析。

### 1.3 realIndex 单调

- 每个事件的 `realIndex` 是文件中物理顺序的索引（从 1 开始）；
- 与 `storyTime` 解耦：storyTime 可有回退（如 flashback），realIndex 不可；
- 编排器在写入前必须把上一行的 realIndex+1 写到新行。

---

## 2. 事件类型

| kind | 触发位置 | 关键字段 |
|---|---|---|
| `project_init` | 首次 open() | metadata.brief, metadata.specVersion |
| `bible_init` | preparation gate 通过 | bibleSnapshot |
| `bible_revision` | 任意阶段对 Bible 的修改 | path, before, after |
| `chapter_planned` | chapter-split gate 通过 | chapters[] |
| `beats_committed` | beat-planning gate 通过 | chapterId, beats[] |
| `draft_committed` | drafting 完成 | chapterId, sceneIds[] |
| `gate_decision` | 每次 gate | stage, scope, decision |
| `revision_brief_created` | HITL request_revision | chapterId, briefId |
| `scene_confirmed` | chapter 进入 PERSISTED 时（每场景一条） | chapterId, sceneId, consequences |
| `chapter_confirmed` | chapter 进入 PERSISTED 时（总结一条） | chapterId, causes:[sceneEventIds] |
| `revisit_chapter` | 已 PERSISTED 的章节被重审 | chapterId, reason |
| `human_action` | 任意 humanAction | chapterId, sessionId, action |
| `project_abort` | abort | reason |

事件的完整 schema 见 `spec/schemas/Event.schema.json`。

---

## 3. 重放算法（生成 WorldSnapshot）

```python
def replay(events_path, storyTime=None):
    snap = empty_snapshot()
    for line in iter_lines(events_path):
        evt = json.loads(line)
        if storyTime and evt.get("storyTime") and evt["storyTime"] > storyTime:
            break
        apply(snap, evt)
    snap["hash"] = hash_snapshot(snap)
    return snap
```

### 3.1 `apply()` 的语义

每种事件 kind 对应一个确定性的 reducer：

```python
def apply(snap, evt):
    if evt["kind"] == "bible_init":
        snap.update_from_bible(evt["bibleSnapshot"])
    elif evt["kind"] == "bible_revision":
        snap.apply_path_change(evt["path"], evt["after"])
    elif evt["kind"] == "scene_confirmed":
        for c in evt["consequences"]:
            apply_consequence(snap, c)
        snap.completedScenes.add(evt["sceneId"])
    elif evt["kind"] == "chapter_confirmed":
        snap.completedChapterIds.append(evt["chapterId"])
        snap.completedOutlineNodeIds.update(evt.get("completedOutlineNodeIds", []))
    elif evt["kind"] == "revisit_chapter":
        snap.completedChapterIds.remove(evt["chapterId"])
        # 配合后续重新发生的 scene_confirmed/chapter_confirmed 把状态拉回
    elif evt["kind"] == "human_action":
        # 通常不直接改 snap；仅作审计
        pass
    elif evt["kind"] == "gate_decision":
        # 不改 snap
        pass
    ...
```

### 3.2 `apply_consequence()` 的语义

`Event.consequences[i]` 是一个原子修改操作：

| op | 含义 | 例 |
|---|---|---|
| `set` | 覆盖路径上的值 | `{"op":"set","path":"characters/ch-001/wealthLevel","value":35}` |
| `inc` | 数值加 | `{"op":"inc","path":"characters/ch-001/wealthLevel","delta":-5}` |
| `mul` | 数值乘 | — |
| `add` | 向数组追加 | — |
| `remove` | 从数组删除 | — |
| `merge` | 对象浅合并 | — |
| `relation_update` | 在 relationships[from][to] 上做增量 | `{"op":"relation_update","from":"ch-001","to":"ch-002","delta":{"trust":+0.2}}` |
| `register_glossary` | 把新术语加入 WorldSnapshot.world.glossary | — |
| `open_hook` | 添加伏笔 | — |
| `close_hook` | 闭合伏笔 | — |

`path` 字段使用 `/` 分隔，**不**用 JSON Pointer 转义（因为 ID 中不会出现 `/`）。

### 3.3 hash_snapshot

```python
def hash_snapshot(snap):
    blob = json.dumps(snap, sort_keys=True, ensure_ascii=False)
    return "sha256:" + sha256(blob.encode("utf-8")).hexdigest()
```

`hash` 字段用于：

- 检测 `state/current.json` 与重放结果是否一致（I-O2）；
- 比较两个 snapshot 是否等价（节省回归测试时间）。

---

## 4. 快照物化策略

为了避免每次都从头重放，编排器可以物化 snapshot 到 `state/snapshots/`：

- 命名约定：`state/snapshots/<storyTime>.json`，storyTime 用 ISO 或自定义 token，文件名安全；
- 触发：每章 PERSISTED 后自动物化一份；
- 失效：当 `revisit_chapter` 事件出现，必须把所有 storyTime > 该 chapter 起点的 snapshot 都标记为失效（移到 `state/snapshots/.stale/`）。

`query_world_snapshot` Skill 的实现：

```python
def query(storyTime):
    # 1. 找最近的 ≤ storyTime 的物化 snapshot
    base = nearest_materialized_le(storyTime)
    # 2. 从 base.recordedAt 之后的事件继续 replay
    snap = clone(base)
    for evt in events_after(base.recordedAt, up_to=storyTime):
        apply(snap, evt)
    snap["hash"] = hash_snapshot(snap)
    return snap
```

---

## 5. 重放一致性自检（推荐 CI）

```python
def selfcheck(project_root):
    events = read_jsonl(f"{project_root}/state/events.jsonl")
    # 5.1 realIndex 单调
    assert all(events[i+1]["realIndex"] == events[i]["realIndex"]+1 for i in range(len(events)-1))
    # 5.2 storyTime 单调（除 flashback 标记）
    ...
    # 5.3 重放后 hash 与 state/current.json.hash 一致
    snap = replay(events)
    cur = read_json(f"{project_root}/state/current.json")
    assert snap["hash"] == cur["hash"], "I-O2 violated"
    # 5.4 每个物化 snapshot 都能从 events 重新生成
    for sp in glob(f"{project_root}/state/snapshots/*.json"):
        regen = replay(events, storyTime=sp.storyTime)
        assert regen["hash"] == read_json(sp)["hash"]
```

此自检建议在 CI / 每次落盘后运行。

---

## 6. 两阶段 commit（PERSISTED）

当 `Chapter.status` 从 `CONFIRMED` 转 `PERSISTED` 时：

```
phase 1 (prepare):
  - 把章节正文合成到 manuscript/<chapterId>.md.tmp
  - 把 scene_confirmed × N + chapter_confirmed 写到 events.jsonl.tmp
  - 把更新后的 current.json 写到 current.json.tmp
phase 2 (commit):
  - fsync 全部 tmp 文件
  - rename 全部 tmp → 正式名（顺序：events.jsonl 优先，因为它是单一真相源）
  - 更新 chapters/chapters.json[i].status = PERSISTED
  - 物化新 snapshot 到 state/snapshots/
```

崩溃恢复：开机时检查残留 `.tmp` 文件——若 events.jsonl.tmp 存在但 events.jsonl 未更新，回滚（删除 tmp）；若 events.jsonl 已更新但 chapters.json 未更新，前进（按 events 重建 chapters.json 的 status）。
