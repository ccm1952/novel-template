# 存储抽象契约

本规范不强制任何特定数据库或文件格式。调用方实现的运行时只需提供两种抽象能力：**KV 存储**与**AppendLog 存储**。MVP 推荐用文件系统直接实现，无需引入数据库。

---

## 一、概念

| 抽象 | 用途 | MVP 实现 |
|---|---|---|
| `KV` | 存储所有"有 ID 的、可重写的"对象（如 Character、Chapter、Project） | 单个 JSON 文件，按 ID 命名 |
| `AppendLog` | 存储事件流，**只追加，不修改** | 一个 `.jsonl` 文件 |
| `Blob`（可选） | 存储大文本（如 SceneDraft 正文） | 单个 Markdown 或 txt 文件 |

调用方实现的运行时按本契约提供的接口对接 Agent，Agent 不感知底层是文件还是数据库。

---

## 二、KV 接口

```ts
interface KVStore {
  get<T>(projectId: string, namespace: string, id: string): Promise<T | null>;
  put<T>(projectId: string, namespace: string, id: string, value: T): Promise<void>;
  delete(projectId: string, namespace: string, id: string): Promise<void>;
  list(projectId: string, namespace: string, prefix?: string): Promise<string[]>;
  exists(projectId: string, namespace: string, id: string): Promise<boolean>;
}
```

- **projectId**：所属 Project，运行时必须保证读写不跨 Project（强隔离）。
- **namespace**：逻辑分类，对应文件系统下的子目录（如 `bible/characters`、`chapters`、`beats`）。
- **id**：对象 ID。

### 必须遵守的约束

1. `put` 必须是原子写（先写临时文件，再 rename）。
2. `put` 之前必须用对应 schema 做校验，失败则抛错不写入。
3. `get` 返回的对象必须再过一次 schema 校验，校验失败视为数据损坏，需告警。
4. `list` 返回的 ID 顺序应稳定（字典序）。

### MVP 文件系统映射

```
<projectRoot>/
└─ <namespace>/
   └─ <id>.json
```

例：

```
my-novels/campus-2026/bible/characters/ch-001.json
my-novels/campus-2026/chapters/chapters.json
my-novels/campus-2026/beats/ch01.json
```

> 当某 namespace 在 `project-layout.md` 中明确为"单文件"（如 `chapters/chapters.json`）时，`list / get / put` 的语义按整文件读写解释。

---

## 三、AppendLog 接口

```ts
interface AppendLogStore {
  append<T>(projectId: string, logName: string, entry: T): Promise<{ offset: number }>;
  readAll<T>(projectId: string, logName: string): AsyncIterable<{ offset: number; entry: T }>;
  readRange<T>(projectId: string, logName: string, fromOffset: number, toOffset?: number): AsyncIterable<{ offset: number; entry: T }>;
  size(projectId: string, logName: string): Promise<number>;
}
```

### 必须遵守的约束

1. `append` 必须串行化执行（同一 logName 同时只能有一个 append 在进行）。
2. `append` 是原子操作（要么完整追加，要么不追加）。
3. 一旦 append 成功，**该 entry 不可修改、不可删除**。
4. `offset` 由运行时决定（推荐用字节偏移或自增整数）。
5. 读取时按追加顺序流式返回。

### MVP 文件系统映射

```
<projectRoot>/state/events.jsonl
```

每行一个 JSON 对象（JSON Lines 格式）。

---

## 四、Blob 接口（可选）

```ts
interface BlobStore {
  putBlob(projectId: string, path: string, content: string): Promise<void>;
  getBlob(projectId: string, path: string): Promise<string | null>;
  deleteBlob(projectId: string, path: string): Promise<void>;
  listBlobs(projectId: string, dir: string): Promise<string[]>;
}
```

用于存储 Markdown / 纯文本：

- `drafts/ch01/scene-01.draft.md`
- `manuscript/ch01.md`
- `delivery/story.md`

MVP 直接对应文件系统路径。

---

## 五、Namespace 标准目录映射

调用方实现时必须按下表把 `namespace → 子目录`：

| Namespace | 子目录 | 单/多文件 | Schema |
|---|---|---|---|
| `meta` | `./` | 多（如 `project.json`） | `Project` |
| `bible.world` | `bible/` | 单 `world.json` | `WorldSetting` |
| `bible.characters` | `bible/characters/` | 多 `<id>.json` | `Character` |
| `bible.relationships` | `bible/` | 单 `relationships.json` | `Relationship[]` |
| `bible.outline` | `bible/` | 单 `outline.json` | `StoryOutline` |
| `bible.style` | `bible/` | 单 `style.json` | `StyleProfile` |
| `chapters` | `chapters/` | 单 `chapters.json` | `Chapter[]` |
| `beats` | `beats/` | 多 `<chapterId>.json` | `Beat[]` |
| `drafts` | `drafts/<chapterId>/` | 多 markdown 与 JSON | `SceneDraft`、`ReviewSession`、`RevisionBrief` |
| `manuscript` | `manuscript/` | 多 markdown | （纯文本） |
| `state.events` | `state/` | 单 `events.jsonl`（AppendLog） | `Event` |
| `state.snapshots` | `state/snapshots/` | 多 `<storyTime>.json` | `WorldSnapshot` |
| `state.current` | `state/` | 单 `current.json` | `WorldSnapshot` |
| `qa` | `qa/` | 多 markdown / JSON | 各类 report |
| `delivery` | `delivery/` | 多 markdown | （纯文本） |

详细的目录结构见 [`project-layout.md`](project-layout.md)。

---

## 六、事务与原子性

MVP 不要求跨文件事务。但下列操作必须保证**单文件原子性**：

- 任何 `put`（KV）；
- 任何 `append`（AppendLog）；
- 章节 CONFIRMED 后的 `events.jsonl` 追加 + `manuscript/<chapterId>.md` 写入，应使用**两阶段提交**：
  1. 先写 `manuscript/<chapterId>.md`（临时文件 + rename）；
  2. 再 append `events.jsonl`；
  3. 若步骤 2 失败，回滚步骤 1。

详见 [`persistence.md`](persistence.md) 的"章节落盘"章节。

---

## 七、并发模型

- 同 Project 内对同一 logName 的 `append`：串行化（互斥锁）。
- 同 Project 内对同一对象的 `put`：串行化（针对该 ID 的锁）。
- 不同 Project 完全并发，无任何共享锁。
- 整库的元信息（如 spec 版本）只读，无并发问题。

---

## 八、最小实现示例（伪代码）

```ts
class FsKVStore implements KVStore {
  async put(projectId, ns, id, value) {
    const schema = resolveSchema(ns);
    validate(value, schema);             // 抛错则不落盘
    const path = pathFor(projectId, ns, id);
    const tmp = path + ".tmp";
    await fs.writeFile(tmp, JSON.stringify(value, null, 2));
    await fs.rename(tmp, path);
  }
  // get / list / exists / delete 略
}

class FsAppendLogStore implements AppendLogStore {
  // 一把进程内互斥锁，按 projectId+logName 取
  async append(projectId, logName, entry) {
    const lock = acquire(`${projectId}:${logName}`);
    try {
      const path = logPathFor(projectId, logName);
      const line = JSON.stringify(entry) + "\n";
      await fs.appendFile(path, line);
      return { offset: (await fs.stat(path)).size };
    } finally {
      lock.release();
    }
  }
  // readAll / readRange / size 略
}
```

---

## 九、未来扩展

预留接口（B2 / B3 阶段或更晚引入）：

- `SnapshotStore`：用于物化视图的高效查询；
- `VectorStore`：用于风格 RAG；
- `LockStore`：用于跨进程协作时的分布式锁。

MVP 不实现上述接口，调用方可在自己的运行时中扩展。
