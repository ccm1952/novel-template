# AI 客户端集成

> 让 Cursor / Claude Code / Cline / Cherry Studio 等 AI 客户端**自动按本模板规范干活**的设置说明。

这条路径完全不写代码，也不需要装 `runtime/`。适合：

- 已经在用 AI 客户端的用户
- 想跟 AI 对话式协作，而不是跑命令行的用户

---

## 一、原理：AGENTS.md 协议

仓库根目录有一份 [`AGENTS.md`](../AGENTS.md)：通用 AI 客户端协议文件。Cursor / Claude Code / Cline / Codex / OpenCode 等都会**自动读取**它，把它当成"项目规则"。

文件内容告诉 AI：

- 你在这个项目里是 X Agent
- 必读的 spec / docs 是哪些
- 硬规则（schema 校验 / Project 隔离 / HITL 强制 / 事件不可变 / 简体中文）
- 默认工作流

所以你只需要：**打开本仓库 → 跟 AI 客户端说话**，AI 就会按规范干活。

---

## 二、各客户端 5 步设置

### 2.1 Cursor

1. 打开 Cursor，`File → Open Folder...` 选本仓库根目录。
2. Cursor 会自动读 `AGENTS.md` + `.cursor/rules/`（本仓库无 rules，全靠 AGENTS.md）。
3. 在 Cursor 设置里填好你的 LLM key（Cursor 自己管）。
4. 打开 chat 面板，先粘一句：

   > 我要新建一部小说。请按 AGENTS.md 担任 IntakeAgent，跟我聊故事种子。

5. AI 会自动读 `spec/agents/intake.md` + prompt 模板，开始问你 3-5 个关键问题。

> Cursor 不太懂的字段，可以补一句"参考 `docs/getting-started.md`"。

### 2.2 Claude Code（命令行）

1. 装好 [Claude Code](https://docs.claude.com/en/docs/claude-code)。
2. `cd /Users/chen/Desktop/Dev/novel-template && claude` 进入仓库。
3. Claude Code 会自动加载 `AGENTS.md`（它原生支持该协议）。
4. 起手对话：

   > 请按 AGENTS.md 担任 IntakeAgent，帮我立项一部校园短篇。

5. 整个流水线都用同一个 Claude Code 会话推进；HITL 时直接在 Claude Code 终端讨论。

### 2.3 Cline / Roo / Continue（VS Code）

1. 装好 Cline 或 Continue 插件，配置 LLM provider 与 key。
2. VS Code 打开本仓库根目录。
3. 让插件读 `AGENTS.md`（部分插件需要手动 `@AGENTS.md` 提及）。
4. 开始对话：

   > Read AGENTS.md and docs/getting-started.md. Then act as IntakeAgent and help me start a new novel.

5. 后续按客户端的交互方式推进。

### 2.4 Cherry Studio / ChatBox / 其他通用 GUI

1. 客户端里配好 provider + key。
2. 在客户端里开启「项目知识库 / 文件夹」功能，选本仓库根目录。
3. 必须能让 AI 自由读 `AGENTS.md` / `spec/` / `docs/`。
4. 起手 prompt（在系统提示里粘）：

   ```text
   你工作在 novel-template 仓库。请先读 AGENTS.md 和 docs/getting-started.md，
   然后按其中的指引担任对应 Agent，帮我推进小说写作。
   所有产出严格按 spec/schemas/ 校验。
   章节级 HITL 强制：写完一章后停下等我审稿。
   ```

5. 然后跟它说"帮我开始第一部小说"。

### 2.5 Codex CLI / OpenCode

1. 装好对应 CLI。
2. `cd` 进仓库。
3. AGENTS 协议原生支持，自动读 `AGENTS.md`。
4. 起手 prompt 同上。

---

## 三、AI 客户端 vs CLI 的对比

| 维度 | AI 客户端 | `novel-cli`（runtime） |
|---|---|---|
| Key 管理 | 客户端管 | `.env` 手填 |
| 模型选择 | 客户端配 | `project.json.llm.tiers` |
| HITL 交互 | 客户端 chat | 终端 REPL / 编辑器 / stop-resume |
| 可重复跑 | 弱（每次对话上下文不同） | 强（命令幂等） |
| 自动化 / 批量 / CI | 不适合 | 适合 |
| Trace / 审计 | 弱 | 强（`trace/` 目录） |
| 适合 | 灵活探索、对话式作者 | 工业化、可复现、多项目 |

**两条路径不冲突**：很多用户用 Cursor 跟 AI 聊到 Bible 定稿，再用 `novel-cli` 批量跑后续章节。

---

## 四、AI 客户端容易翻车的场景

### 4.1 客户端读不到 spec

部分客户端不会自动遍历整个项目。补一句：

> 请先打开并读 `AGENTS.md`、`docs/getting-started.md`、`spec/pipeline.md`、`spec/agents/intake.md`。

### 4.2 模型上下文不够

整套 spec + Bible 加起来可能 50k+ tokens。**用支持 128k+ 上下文的模型**（Claude Sonnet 4.5 / GPT-4o / DeepSeek-V3 / Qwen-Long / Kimi 128k 都行）。

### 4.3 客户端自动改了不该改的文件

加一句保护：

> 严禁修改 `spec/` / `extensions/` / `templates/` / `examples/` 下的任何文件。
> 只能读写 `my-novels/<my-project>/` 下的文件。

### 4.4 客户端跳过 HITL 自动落盘

加一句强约束：

> `project.json.hitl.enabled = true` 时章节级 HITL 强制。
> AI 自检通过后必须停下，**不允许**自动写入 manuscript/。

---

## 五、推荐组合

| 场景 | 客户端 | 模型 |
|---|---|---|
| 入门尝鲜，对话式探索 | Cursor / Claude Code | Claude Sonnet 4.5 |
| 国内可访问 + 低成本 | Cherry Studio / ChatBox + DeepSeek | DeepSeek-V3 |
| 自动化跑量 | `novel-cli` | DeepSeek + OpenAI 终审 |
| 本地模型 | `novel-cli` + Ollama | qwen2.5:14b/72b |
| 长篇创作 | `novel-cli` + Qwen-Long / Moonshot 128k | qwen-plus-long |

---

## 六、下一步

- 客户端配好了 → 直接看 [`getting-started.md`](getting-started.md) 走流程
- 想用 CLI → 看 [`../runtime/README.md`](../runtime/README.md)（runtime 实装后）
- 想了解每个 Agent 在做什么 → 看 [`../spec/agents/`](../spec/agents/)
