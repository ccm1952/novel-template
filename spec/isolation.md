# 强隔离原则与硬约束

不同 Project 之间**不得**有任何可变状态共享。本文给出强制性约束清单，调用方实现的运行时必须遵守。

---

## 一、为什么必须强隔离

- 不同小说的世界、人物、关系完全独立，串流会产生灾难性逻辑混乱。
- 多用户场景下，强隔离是基础的信任保障。
- 简化错误溯源：一个 Project 出问题不会污染其他 Project 的数据。
- 便于备份与版本控制：单一 Project 目录即可单独存档、回放、克隆。

---

## 二、硬约束（违反者运行时必须拒绝执行）

### I-01 路径根注入

所有 Agent / Skill / Validator 收到的输入必须显式包含 `projectRoot`，禁止使用以下方式确定路径：

- `process.cwd()`
- 进程级全局变量
- 写死的绝对路径（除了 `templateRoot`）

### I-02 写入边界

Agent / Skill 只能写入 `projectRoot/` 内的文件。禁止：

- 写入 `templateRoot/` 下任何路径；
- 写入其他 `projectRoot`；
- 写入系统目录或临时目录之外的位置（除非调用方明确配置）。

### I-03 读取边界

Agent / Skill 只能读取：

- 自己的 `projectRoot/` 下任意文件；
- `templateRoot/spec/`（只读）；
- `templateRoot/extensions/` 中被本 Project 启用的扩展（只读）。

禁止读取：

- 其他 Project 的目录；
- `templateRoot/extensions/` 中未被启用的扩展；
- `templateRoot/my-novels/` 中的其他小说目录。

### I-04 共享变量禁用

运行时不得维持以下形式的全局可变状态：

- 跨 Project 共享的内存缓存（除了 schema、扩展定义等只读项）；
- 单例 WorldState、单例 Character 表；
- 全局事件总线（除非通过 projectId 严格分桶）。

允许的全局只读缓存：

- schema 解析结果；
- 扩展 manifest 解析结果；
- LLM 客户端实例（其状态对 Project 无可见性）。

### I-05 schema 校验前置

所有 KV / AppendLog 的写入必须先通过对应 schema 的校验。未校验直接落盘的实现视为违规。

### I-06 ID 命名约定

所有对象 ID 必须满足：

- 仅使用 `[a-zA-Z0-9_-]`，禁止包含点号、斜杠、空格、Unicode 字符；
- Project ID 还必须满足文件系统名规范（不含 Windows 保留字符）；
- 长度 ≤ 64。

### I-07 跨 Project 引用禁止

任何 schema 对象的字段不得引用其他 Project 的对象（例如某个 `Character.refsTo` 指向另一部小说的角色）。如确需共享角色 / 世界，待未来通过显式的"共享库"机制处理，本规范当前版本不允许。

### I-08 锁文件

运行时进程启动时必须在 `<projectRoot>/state/.lock` 写入：

```jsonc
{
  "pid": 12345,
  "host": "host-id",
  "startedAt": "2026-05-14T10:00:00Z",
  "expiresAt": "2026-05-14T22:00:00Z"
}
```

- 已存在未过期 `.lock` 时新进程拒绝启动；
- 进程退出时清理 `.lock`；
- 超过 `expiresAt` 的 `.lock` 可被自动清理（默认 12 小时）。

### I-09 路径解析

`templateRoot` 通过以下优先级解析：

1. `project.json.templateRoot`（相对路径，相对于 `projectRoot`）；
2. 环境变量 `NOVEL_TEMPLATE_ROOT`；
3. 调用方运行时显式传入。

不允许在代码内硬编码 `/Users/.../novel-template`。

### I-10 trace 路径

若启用 trace（`project.trace.enabled = true`），日志必须写入 `<projectRoot>/trace/...`，禁止写入模板目录或全局目录。

---

## 三、违反约束的处理

| 违反类型 | 处理 |
|---|---|
| 写入路径越界 | 抛出 `ISOLATION_WRITE_VIOLATION` 错误，写入失败 |
| 读取路径越界 | 抛出 `ISOLATION_READ_VIOLATION` 错误，读取失败 |
| Schema 校验绕过 | 抛出 `SCHEMA_VALIDATION_SKIPPED` 错误，操作失败 |
| 锁文件冲突 | 抛出 `PROJECT_LOCKED` 错误，运行时拒绝启动 |
| 全局共享检测到（仅在 strict 模式） | 告警 + 阻塞测试运行 |

---

## 四、隔离与扩展机制的关系

扩展可以读写：

- 自身 manifest 声明的 schema 字段；
- 通过 `requires.reads` 显式声明的其他 schema 字段；
- 自身在 `requires.skills` 中声明的 Skill。

不允许：

- 跨 Project 读取数据；
- 越权访问未声明的字段；
- 在 Project 之外注入数据。

具体见 [`extensions.md`](extensions.md) 的"生产者契约"章节。

---

## 五、调用方实现自检清单

调用方在测试自己的运行时实现是否满足隔离要求时，可参考以下清单：

- [ ] 多 Project 并发跑时，互相不污染（用同名字段做污染检测）。
- [ ] 强制写入 `templateRoot/` 时被拦截。
- [ ] 强制写入其他 `projectRoot/` 时被拦截。
- [ ] 一个 Project 崩溃时，其他 Project 仍可正常运行。
- [ ] 删除一个 Project 的目录后，其他 Project 不受影响。
- [ ] `embed` 向量缓存按 Project 分桶（如有缓存）。
- [ ] LLM 调用 metadata 中 `projectId` 字段正确填写。
- [ ] 锁文件机制可正常工作。

---

## 六、为什么不引入"跨 Project 共享"

短期内不引入的理由：

- 共享角色 / 世界会引入"哪个 Project 是真理之源"的问题，需要复杂的所有权与冲突解决机制；
- 多数实际场景下，作者更倾向于复制后改写而非真的共享；
- MVP 阶段先把基础流程跑通，避免引入过早的复杂度。

未来如果有需求，可以通过以下方式开放：

- 显式的"世界库"目录（与 Project 平级，只读）；
- 在 `project.json` 中声明 `world.extendsFrom = "lib.xxx"`；
- 通过运行时按引用合并，而非真正共享可变状态。

——但这些都不在 0.x 版本范围内。
