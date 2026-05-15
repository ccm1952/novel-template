# 项目初始化与 `project.json`

> 一份小说项目的"身份证"。所有 Agent 启动前都要先读它。

---

## 一、这个文件长什么样

- **位置**：`<projectRoot>/project.json`
- **schema**：[`spec/schemas/Project.schema.json`](../../spec/schemas/Project.schema.json)
- **参考实例**：[`examples/short-story-001/project.json`](../../examples/short-story-001/project.json)

完整规格见 [`spec/project-layout.md`](../../spec/project-layout.md) 第三节。下面只说你**最常改**的几个字段。

---

## 二、初始化

### 用脚本（推荐）

```bash
cd /Users/chen/Desktop/Dev/novel-template
scripts/new-novel.sh my-first-novel "我的第一部小说"
```

脚本会生成最小可用的 `project.json` + 全套目录骨架 + 独立 git 仓库。

### 用 AI

```text
请按 spec/schemas/Project.schema.json 在 my-novels/my-first-novel/ 创建 project.json。
- id: my-first-novel
- title: 我的第一部小说
- language: zh-CN
- genre: 校园群像
- targetWords: 8000
- lengthCategory: short
- 启用扩展：character.base / background.standard / personality.bigfive / appearance / speech-habits / arc.three-stage / style.campus-fresh
- HITL granularity = chapter
完成后自检 schema。
```

### 手动复制示例

```bash
cp -R examples/short-story-001 my-novels/my-first-novel
cd my-novels/my-first-novel
rm -rf .git bible chapters beats drafts manuscript state reviews
# 重新建空骨架
mkdir -p bible/characters chapters beats drafts manuscript state state/snapshots
# 改 project.json 里的 id / title / synopsis
```

---

## 三、字段速查

最常调整的 7 组：

### 3.1 身份字段

```jsonc
{
  "id": "my-first-novel",          // 必须，全局唯一，^[a-zA-Z0-9_-]{1,64}$
  "title": "我的第一部小说",
  "language": "zh-CN",
  "genre": "校园群像",
  "targetWords": 8000,
  "lengthCategory": "short",       // short / novella / novel
  "synopsis": "一句话故事概要。"
}
```

> `lengthCategory` 影响 ChapterSplitter 的章数范围与 longform 规则的启用。短篇 `short`，中篇 `novella`，长篇 `novel`。

### 3.2 模板根 & 版本

```jsonc
{
  "specVersion": "0.1.0",
  "templateRoot": "../..",          // 相对路径指回模板仓库
  "localExtensionsDir": "extensions" // 可选；本 Project 私有扩展位置
}
```

模板升级时 `specVersion` 用于 Orchestrator 的兼容性检查。一般不要随手改，由迁移工具或 AI 在升级时改。

### 3.3 启用哪些扩展

```jsonc
{
  "enabledExtensions": [
    "ext.character.base@^0.1.0",
    "ext.character.background.standard@^0.1.0",
    "ext.character.personality.bigfive@^0.1.0",
    "ext.character.personality.mbti@^0.1.0",        // 可选并列
    "ext.character.appearance@^0.1.0",
    "ext.character.speech-habits@^0.1.0",
    "ext.character.arc.three-stage@^0.1.0",
    "ext.character.trajectory.branches@^0.1.0",     // 可选：支线发展
    "ext.style.campus-fresh@^0.1.0"
  ]
}
```

详见 [`extensions.md`](extensions.md)。

### 3.4 规则覆盖

```jsonc
{
  "rules": {
    "disable": ["S-PARA-LEN-01"],            // 想关掉某条软规则
    "override": {
      "S-DIALOGUE-01": { "severity": "nice" } // 把某条软规则降级
    }
  }
}
```

**硬规则（`R-*`）不能 disable / override**，必拒。

### 3.5 HITL（人工审稿）

```jsonc
{
  "hitl": {
    "enabled": true,             // 默认就开着，强烈不建议关
    "granularity": "chapter",    // 短篇默认 chapter；最后一章太长时可临时 scene
    "maxDiscussionRounds": 6,    // 跟 AI 来回讨论的最大轮数
    "autoAcceptIfNoIssue": false // AI 自检 0 issue 是否自动接受（一般 false）
  }
}
```

详见 [`hitl.md`](hitl.md)。

### 3.6 运行时阈值

```jsonc
{
  "runtime": {
    "maxConcurrentLlmCalls": 3,
    "maxStageRetries": 2,
    "maxRevisionRounds": 3,                 // 一章最多修订几轮
    "aiValidationCriticalThreshold": 0,     // 允许的 critical issue 上限，一般 0
    "aiValidationScoreThreshold": 0.75,     // AI 自检过线分
    "qaScoreThreshold": 0.8,                // 终审过线分
    "strictExtensions": true,
    "tokenBudget": 500000
  }
}
```

写不下去想"放水"时，可以临时调低 `aiValidationScoreThreshold` 到 0.6 试跑，但不建议长期开。

### 3.7 LLM 分层

```jsonc
{
  "llm": {
    "tiers": {
      "small":  { "purpose": ["voicer", "continuity-checker", "style-auditor"] },
      "medium": { "purpose": ["scene-writer", "beat-planner", "reviser"] },
      "large":  { "purpose": ["plot-architect", "director"] }
    }
  }
}
```

把高耗费的 Agent（`plot-architect` / `director`）放在更强的 tier，常用 Agent（`continuity-checker`）放小 tier 省钱。具体 tier 到模型的映射由编排器实现负责，模板不强求。

---

## 四、常见调整场景

| 你想做的事 | 改哪里 |
|---|---|
| 把一篇短篇切成中篇 | `lengthCategory` → `novella`、`targetWords` 调到 30000、ChapterSplitter 会自动改章数范围 |
| 想关闭对白比例检查 | `rules.disable += ["S-DIALOGUE-01"]` |
| 暂时让 AI 不要找你审稿 | **不推荐**。要做也只关单章：`hitl.granularity` 临时改 `none`，章节完成后改回来 |
| 改风格 | `style: "ext.style.cold-restrained"` + 把 `enabledExtensions` 里旧风格替换 |
| 把所有 LLM 调用都用 medium | `llm.tiers.medium.purpose: ["*"]`（如果编排器支持通配） |

---

## 五、自检

改完 `project.json` 后，让 AI：

```text
请用 spec/schemas/Project.schema.json 校验 project.json。
报告 schema 不通过的字段。
```

或者跑模板根目录：

```bash
python tests/run_all.py
```

只要不动 `examples/`、不引入新的 schema 字段，原有测试不会因为你的项目改动而挂。

---

## 六、常见坑

- **`templateRoot` 路径写错**：在 `my-novels/<your-novel>/` 下应为 `"../.."`，因为模板根目录在它的两级父目录。
- **`enabledExtensions` 写不带版本号**：必须带 `@semver`，否则 Orchestrator 在 `strictExtensions=true` 时会拒。
- **`hitl.enabled=false` 是危险操作**：会导致 AI 一路写到底没有人工节点。MVP 阶段强烈保持 `true`。
- **`R-` 开头的规则放进 `rules.disable`**：模板会忽略，硬规则一定生效。

---

## 下一步

- 配置好了 → 去 [`world.md`](world.md) 写世界观
- 想批量改字段 → 让 AI 按 [`../reference/ai-prompts-cookbook.md`](../reference/ai-prompts-cookbook.md) 里 "修订 project.json" 一节操作
