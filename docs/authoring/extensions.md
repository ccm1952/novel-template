# 启用 / 禁用 / 自写扩展

> 模板的所有"可换零件"都是扩展：人物模块、风格、规则、Skill、阶段步骤。本文教你**用**。
> 想**做**一个扩展，看 [`spec/extensions.md`](../../spec/extensions.md)。

---

## 一、扩展是什么

每个扩展是一个独立目录，含一个 `manifest.json`。`project.json.enabledExtensions` 列出本项目启用了哪些。**未启用的扩展对项目不生效**。

```
extensions/
├── character-base/                manifest.json + 模板字段
├── character-background-standard/
├── character-personality-bigfive/
├── character-personality-mbti/
├── character-appearance/
├── character-speech-habits/
├── character-arc-three-stage/
├── character-trajectory-branches/
├── style-campus-fresh/
├── style-cold-restrained/
└── style-witty-colloquial/
```

扩展类型（`manifest.json.kind`）：

| kind | 说明 |
|---|---|
| `character_module` | 给 Character 挂一个 `modules.<hook>` 子结构 |
| `style_profile` | 提供一份 `StyleProfile` 默认值 |
| `agent_module` | 替换 / 包装某个 Agent（高级） |
| `skill` | 注册一个新的 Skill |
| `rule` | 注册一条新的规则 |
| `schema_patch` | 在某个 schema 上添字段（必须放在 modules 命名空间） |
| `stage_module` | 注册新的 pipeline 阶段（高级） |

---

## 二、查看 / 启用 / 禁用

### 2.1 看启用了哪些

```bash
jq .enabledExtensions project.json
```

或者让 AI：

```text
列出 project.json.enabledExtensions，按类型分组。
对每个扩展，简要说明它启用后我能用到什么字段 / 规则。
```

### 2.2 启用一个新扩展

```text
请把 ext.character.personality.mbti 加到 project.json.enabledExtensions。
版本约束 ^0.1.0。
启用后 Character.modules.personality.mbti 可被填写。
完成后用 Project.schema.json 自检。
```

### 2.3 禁用一个扩展

```text
我决定不用 trajectory.branches。请：
1. 从 project.json.enabledExtensions 中移除
2. 扫一遍 bible/characters/*.json，把所有 modules.trajectory 字段删除
3. 报告我删了哪些数据，方便回滚
```

> **慎重**：禁用一个 character_module 类扩展会让所有用过该 module 的角色失去对应数据。先备份。

### 2.4 切换风格扩展

```text
我要把风格从 campus-fresh 换成 cold-restrained。请：
1. enabledExtensions 把 ext.style.campus-fresh 替换为 ext.style.cold-restrained
2. bible/style.json 的 extensionRef 改为 ext.style.cold-restrained
3. 评估当前 bible/style.json 的字段是否还合适，必要时调整
4. 追加一条 bible_revision 事件
```

---

## 三、扩展版本与冲突

### 3.1 版本约束

```
ext.character.base@^0.1.0
ext.character.personality.bigfive@~0.1.2
ext.style.campus-fresh@>=0.1.0 <0.2.0
```

遵循 SemVer。建议用 `^0.1.0` 形式，自动兼容 patch / minor 升级。

### 3.2 冲突解析（同 hook 多扩展）

允许同 hook 多个扩展并列（例如 bigfive + mbti 同时挂 `Character.modules.personality`）。规则：

- 默认**子命名空间隔离**：bigfive 写 `personality.bigfive`，mbti 写 `personality.mbti`，互不污染；
- 如果两个扩展声明写同一个子命名空间，**`project.json` 中先列的赢**；
- `manifest.json.conflictsWith` 显式声明的不允许同时启用。

详细规则见 [`spec/orchestrator/extension-loader.md`](../../spec/orchestrator/extension-loader.md)。

---

## 四、内置扩展速查

### 角色模块（`character_module`）

| ID | 给 Character 加什么 |
|---|---|
| `ext.character.base` | `core` 字段（必须启用） |
| `ext.character.background.standard` | `modules.background`：家境 / 教育 / 经济史 / 关键事件 |
| `ext.character.personality.bigfive` | `modules.personality.bigfive`：5 维 0-1 + 显性特质 |
| `ext.character.personality.mbti` | `modules.personality.mbti`：MBTI + 认知功能 |
| `ext.character.appearance` | `modules.appearance`：脸 / 身材 / 气场 / 衣着 / 标志动作 |
| `ext.character.speech-habits` | `modules.speech`：口头禅 / 禁用词 / 修辞 / 对白长度 |
| `ext.character.arc.three-stage` | `modules.arc`：起态 / 终态 / 关键转折 |
| `ext.character.trajectory.branches` | `modules.trajectory`：多种可能的发展支线 |

### 风格（`style_profile`）

| ID | 适合 |
|---|---|
| `ext.style.campus-fresh` | 校园 / 青春 / 微抒情 |
| `ext.style.cold-restrained` | 冷峻 / 克制 / 心理悬疑 |
| `ext.style.witty-colloquial` | 都市 / 喜剧 / 口语 |

---

## 五、本项目私有扩展

`<projectRoot>/extensions/<your-ext-id>/` 是私有扩展位置。`project.json.localExtensionsDir` 默认指向 `extensions`。

**适合做私有扩展的场景**：

- 给本项目设计一个角色独有的 module（如「修真境界」）
- 给本作专属的风格细化（如「90 后女作家风格」）
- 临时拉一条只对本项目生效的软规则

私有扩展的 `manifest.json` 写法与全局扩展完全一样。详见 [`spec/extensions.md`](../../spec/extensions.md)。

---

## 六、想做某事

| 你想做的事 | 怎么做 |
|---|---|
| 看某扩展提供了哪些字段 | 读 `extensions/<id>/EXTENSION.md` 与 `manifest.json` |
| 改某扩展的默认值（不动模板） | **不要**直接改 `extensions/<id>/`；在 `bible/style.json` 等本项目文件里**覆盖**对应字段 |
| 把全局扩展拉成本地私有版本 | `cp -R extensions/<id> my-novels/<project>/extensions/<id>`，改 manifest 里的 `id` 加自定义后缀；启用本地版本，禁用全局版本 |
| 给本项目新增一条软规则 | 在 `<projectRoot>/extensions/local-rule-XXX/` 下写一个 `rule` kind 的扩展 + YAML 规则文件，加到 enabledExtensions |
| 升级模板后扩展不兼容 | 看扩展 `manifest.json.specVersion` 是否声明了 `<` 当前 spec；若不兼容，等扩展作者发新版或本地分叉一份 |

---

## 七、常见坑

- **写了 modules 字段但没启用对应扩展**：在 `strictExtensions=true` 下被 Orchestrator 拒。
- **同时启用两个 `style_profile`**：MVP 不允许。`project.json.style` 字段唯一指定一个。
- **删了一个扩展但没清 modules 数据**：schema 校验过得了（modules 是 `additionalProperties: true`），但读到没扩展支持的字段时下游 Agent 行为不可预测。**禁用即清数据**。
- **私有扩展 `id` 与全局重名**：Orchestrator 报冲突。给私有扩展加 `.local` 后缀，如 `ext.style.campus-fresh.local`。

---

## 下一步

- 想做新扩展 → [`spec/extensions.md`](../../spec/extensions.md)
- 想看每个扩展的字段定义 → `extensions/<id>/EXTENSION.md`
