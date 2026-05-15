# 扩展机制

`novel-template` 的所有可变能力（Schema 字段、Agent 行为、Skill 集合、Rule 集合、风格、阶段步骤）都通过**统一的扩展机制**注入。本文规定扩展的形态、注册方式、加载顺序、冲突合并与生效范围。

---

## 一、设计原则

| 原则 | 含义 |
|---|---|
| 开放-封闭 | 核心 schema / Agent / Skill 不动，扩展通过外挂模块叠加 |
| 声明式发现 | 所有扩展都有 manifest，框架按目录扫描自动注册 |
| 可组合 | 同类扩展可叠加（多个"人物模块"协同填充一个 Character） |
| 可替换 | 内置 Agent 可被同 ID 的外部 Agent 覆盖（需显式 `mode: replace`） |
| 可隔离 | 扩展可启用 / 禁用，可按 Project 范围生效 |
| 可版本化 | 每个扩展声明依赖 spec 版本与其他扩展版本 |
| 契约稳定 | 扩展只能读写已声明的 schema 字段；新字段必须通过 schema 扩展声明 |

---

## 二、扩展包结构

所有扩展都遵循统一的目录形态：

```
<extension-id>/
├─ EXTENSION.md         （必需）人类可读说明 + YAML frontmatter
├─ manifest.json        （必需）机器可读注册信息
├─ schema-ext.json      （可选）对基础 schema 的扩展
├─ prompts/             （可选）prompt 片段
├─ rules/               （可选）规则定义
├─ skills/              （可选）所附带的 Skill
└─ examples/            （可选）使用示例
```

### `EXTENSION.md` 形态

参照 Cursor SKILL.md 约定，第一段是 YAML frontmatter，后跟自由 Markdown 说明：

```yaml
---
id: ext.character.background.standard
name: 角色背景模块（标准）
kind: agent_module
version: 0.1.0
specVersion: ">=0.1.0 <1.0.0"
description: 为角色填充家庭、教育、关键经历等背景信息
tags: [character, background]
---
```

正文部分描述：模块做什么、它读什么字段、它写什么字段、它依赖哪些其他模块、如何配置。

### `manifest.json` 形态

`manifest.json` 是 `EXTENSION.md` frontmatter 的机器可读副本，加上更严格的字段。其完整 schema 见 [`extension-manifest.schema.json`](extension-manifest.schema.json)。最小示例：

```json
{
  "id": "ext.character.background.standard",
  "name": "角色背景模块（标准）",
  "kind": "agent_module",
  "version": "0.1.0",
  "specVersion": ">=0.1.0 <1.0.0",
  "extends": { "agent": "character-designer" },
  "provides": {
    "hook": "background",
    "schemaPatch": "schemas/Character#modules/background"
  },
  "priority": 50,
  "enabled": true,
  "scope": "global"
}
```

---

## 三、扩展的种类（kind）

| kind | 含义 | 典型示例 |
|---|---|---|
| `agent_module` | 挂载在某个 Agent 的某个 hook 上的子模块 | 人物背景、性格、外貌等模块 |
| `agent_replace` | 整体替换一个内置 Agent 的实现 | 用自家 SceneWriter 覆盖默认实现 |
| `agent_wrap` | 在某个 Agent 调用前后插入中间件 | 调用前注入额外上下文、调用后做后处理 |
| `skill` | 注册一个新的 Skill | 自定义"古诗词生成"Skill |
| `rule` | 注册一条或多条规则 | 自定义"禁止某关键词"硬规则 |
| `schema_patch` | 仅扩展某个 schema 的命名空间字段 | 仅声明 Character 的新模块字段，不带 Agent 逻辑 |
| `style_profile` | 注册一份风格档案 | 校园清新、冷峻克制 |
| `stage_module` | 在阶段流水线中插入新的步骤 | 在 preparation 阶段后增加"关系网生成"步骤 |
| `rubric` | 注册一个新的 rubric 评分表 | 自定义"少年漫风格符合度"评分 |

调用方实现的运行时**必须支持**前 8 种；`rubric` 是可选支持。

---

## 四、Schema 扩展机制

基础 schema 都预留了"扩展挂载点"。最典型的是 `Character.schema.json`：

```json
{
  "$id": "schemas/Character",
  "type": "object",
  "required": ["id", "name", "core"],
  "properties": {
    "id": { "type": "string" },
    "name": { "type": "string" },
    "core": { "$ref": "#/$defs/Core" },
    "modules": {
      "type": "object",
      "description": "扩展模块挂载命名空间",
      "additionalProperties": true
    }
  }
}
```

扩展通过 `schema-ext.json` 声明其在 `modules.<hookName>` 下写入的字段结构，例：

```json
{
  "$id": "schemas/Character#modules/background",
  "type": "object",
  "properties": {
    "birthplace": { "type": "string" },
    "family": { "type": "object" },
    "education": { "type": "array" },
    "traumaticEvents": { "type": "array" },
    "formativeRelations": { "type": "array" }
  }
}
```

运行时在校验 Character 实例时，会合并所有已启用扩展声明的子 schema，对 `modules.*` 做严格校验。

### 命名空间规则

- 每个 `agent_module` 类扩展在 `modules.<provides.hook>` 写入；
- 同一 hook 下若有多个扩展（如 `personality.bigfive` 与 `personality.mbti`），应使用**子命名空间**避免冲突：
  - `modules.personality.bigfive`
  - `modules.personality.mbti`
- 子命名空间由扩展的 `provides.subNamespace` 字段声明。

---

## 五、Agent 扩展模式

### Replace（替换）

```json
{
  "kind": "agent_replace",
  "extends": { "agent": "scene-writer" },
  "mode": "replace",
  "priority": 100
}
```

只能有一个 `replace` 同时生效，否则按 priority 取高；priority 相同则报启动错误。

### Wrap（中间件）

```json
{
  "kind": "agent_wrap",
  "extends": { "agent": "scene-writer" },
  "hook": "before | after | around",
  "priority": 50
}
```

多个 wrap 按 priority 升序套娃（高优先级在外层）。

### Module（hook 切面）

```json
{
  "kind": "agent_module",
  "extends": { "agent": "character-designer" },
  "provides": { "hook": "background" }
}
```

Agent 在自己的 spec 中定义有限的 hook 序列。运行时按 hook 顺序遍历，每个 hook 内并发或顺序调用所有匹配的扩展模块。

---

## 六、Stage 扩展模式

```json
{
  "kind": "stage_module",
  "extends": { "stage": "preparation" },
  "provides": {
    "stepId": "relationship-bootstrap",
    "position": "after:character-designer"
  }
}
```

`position` 可取：

- `before:<stepId>` 在某步骤之前；
- `after:<stepId>` 在某步骤之后；
- `start` 阶段开头；
- `end` 阶段结尾。

阶段流水线允许扩展插入新步骤，但不允许覆盖或删除 [`pipeline.md`](pipeline.md) 定义的核心步骤。

---

## 七、加载顺序与冲突合并

### 加载顺序

1. 按目录扫描所有 `manifest.json`；
2. 校验每个 manifest 的 schema 合法性；
3. 校验 `specVersion` 与当前规范版本相容；
4. 解析 `dependsOn`，做拓扑排序；存在循环依赖则启动失败；
5. 按 Project 配置（`enabledExtensions`）过滤；
6. 对同 hook 下的扩展按 `priority` 升序排序；priority 相同则按 ID 字典序。

### 冲突合并

| 冲突类型 | 处理 |
|---|---|
| 同命名空间字段冲突 | **高 priority 覆盖低 priority** |
| 数值字段（如 personality weights）双方都给 | 按 Reducer 策略合并（每个 hook 在所属 Agent spec 中声明 Reducer，默认覆盖） |
| 同 schema 字段被两个扩展同时声明，且未显式 `conflictsWith` | 启动失败 |
| 同 ID 的扩展加载多份 | 启动失败 |
| Replace 模式 ≥ 2 个 priority 相等 | 启动失败 |

所有合并过程会写入 `state/audit.log`（若 Project 启用），便于事后追溯。

---

## 八、Project 级启用与覆盖

`project.json` 控制每部小说启用哪些扩展：

```json
{
  "enabledExtensions": [
    "ext.character.base@^0.1",
    "ext.character.background.standard@^0.1",
    "ext.character.personality.bigfive@^0.1",
    "ext.character.personality.mbti@^0.1",
    "ext.character.appearance@^0.1",
    "ext.character.speech-habits@^0.1",
    "ext.character.arc.three_stage@^0.1",
    "ext.character.trajectory.branches@^0.1",
    "ext.style.campus-fresh@^0.1"
  ],
  "rules": {
    "disable": ["S-DIALOGUE-01"],
    "override": { "S-PACE-01": { "severity": "nice" } }
  }
}
```

### 硬规则不可被扩展覆盖

- 凡 ID 以 `R-` 开头的硬规则：禁止 `disable`、禁止 `override.severity`。
- 凡 ID 以 `S-` 开头的软规则：允许 `disable`、允许 `override.severity`。
- 凡扩展自身注册的规则（ID 以 `X.` 开头）：默认软规则，可按需声明为硬规则。

---

## 九、生效范围（scope）

| scope | 含义 |
|---|---|
| `global` | 所有 Project 默认可见；仍需在 `enabledExtensions` 中显式启用 |
| `project` | 仅在指定 Project 内可见，且仅该 Project 内的 `enabledExtensions` 才能引用；用于私有扩展 |

`global` 扩展放在模板仓库的 `extensions/` 目录下；`project` 扩展放在该小说仓库的 `extensions/` 目录下（路径在 `project.json.localExtensionsDir` 指定）。

---

## 十、扩展依赖与版本

`manifest.json.dependsOn` 用语义化版本约束声明依赖：

```json
{
  "dependsOn": [
    { "id": "ext.character.base", "version": "^0.1.0" },
    { "id": "ext.character.personality.bigfive", "version": "^0.1.0" }
  ]
}
```

启动时若依赖缺失或版本不兼容，则该扩展跳过并发出警告（默认）或启动失败（`project.json.runtime.strictExtensions = true` 时）。

---

## 十一、错误降级（onFailure）

扩展执行抛错时，框架按 manifest 中 `onFailure` 字段处理：

| 取值 | 行为 |
|---|---|
| `skip`（默认） | 跳过本扩展，继续后续 |
| `retry` | 重试（最多 `runtime.maxStageRetries` 次） |
| `fail` | 中断当前阶段，进入 HITL 或交回调用方处理 |

---

## 十二、生产者契约

任何扩展模块在运行时必须：

1. 只写入 `provides.fields`（schema patch 中声明的字段）。
2. 不修改其他扩展的输出；冲突由 Reducer 处理。
3. 不调用未声明在 `requires.skills` 中的 Skill。
4. 不读取未声明在 `requires.reads` 中的字段。
5. 失败时返回结构化错误（含 `code`, `message`, `severity`），不抛裸异常。

违反者由运行时拦截并记录到审计日志。
