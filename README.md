# novel-template

一套**可被任意 AI 调用**的小说写作框架规范。它定义了从立项、人物世界观准备、章节拆分、场景写作、自动校验、人工审稿，到最终交付的全流程契约，并通过模块化扩展机制支持持续演化。

> 本仓库包含两层：
>
> 1. **规范层**（`spec/` / `extensions/` / `templates/` / `examples/` / `docs/`）：不绑定任何语言的契约 + 文档。
> 2. **运行时层**（`runtime/`，可选）：一个最小 Python CLI `novel-cli`，让作者**填好 key 就能跑**。
>
> 你可以**只用规范层**（让 Cursor / Claude Code 等 AI 客户端读 [`AGENTS.md`](AGENTS.md) 后接管），也可以**用 `novel-cli`** 工业化跑量；两条路径并存。

---

## 设计目标

- **可调用**：每个阶段、每个 Agent、每个 Skill 都有明确的输入 / 输出 JSON Schema，AI 程序可以直接消费。
- **多人可用**：每部小说是一个独立的 Project，状态完全隔离，互不污染。
- **覆盖全阶段**：立项 → 准备 → 章节拆分 → Beat 规划 → 场景成稿 → AI 校验 → 人工审稿 → 修订 → 终审 → 交付。
- **可扩展**：规则、Agent、Skill、Schema、风格、阶段步骤都可通过 manifest 注册的扩展模块叠加，核心不需改动。
- **可校验**：每个阶段都有 Gate 验收门 + Rubric 评分；硬规则违反必拒，软规则降级建议。
- **支持人工介入**：以章节为最小审稿单位，AI 写完先自检，再交由人工讨论、提建议、确认后才落盘。

---

## 快速上手

### 路径 A：跟 AI 客户端聊（零代码，1 分钟开始）

在 [Cursor](https://cursor.com) / [Claude Code](https://docs.claude.com/en/docs/claude-code) / Cline / Cherry Studio 里：

1. 打开本仓库根目录
2. 客户端会自动读 [`AGENTS.md`](AGENTS.md)
3. 跟 AI 说：「按 AGENTS.md 帮我立项一部校园短篇」

详见 [`docs/setup-ai-client.md`](docs/setup-ai-client.md)。

### 路径 B：装 CLI + 填 key 即用（5 分钟）

```bash
cd /Users/chen/Desktop/Dev/novel-template
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

novel-cli init                                # 交互式向导：选 provider、填 key
novel-cli doctor                              # 验证配置
novel-cli new my-first-novel "我的第一部小说"
novel-cli intake my-first-novel               # 粘贴故事种子，Ctrl+D 提交
novel-cli prepare my-first-novel              # 生成 World / Chars / Outline / Style
```

支持 **DeepSeek / 通义 Qwen / 智谱 GLM / Moonshot / OpenAI / Anthropic** 6 个 provider。怎么拿 key：[`docs/setup-llm.md`](docs/setup-llm.md)。

`novel-cli` 已实装 **Stage 0–6 短篇全流程**（立项 → Bible → 拆章 → 写作 → HITL → 落盘 → 全文终审 → 交付）；从零起的新项目会在流水线中**自动**写入跨章 metadata 事件（Phase 4 A 路径，见 [`docs/PHASE4-HANDOFF.md`](docs/PHASE4-HANDOFF.md)）。早期项目若 `qa` 误报，可用 `novel-cli backfill-events` 一次性补救。CLI 与 AI 客户端路径可并存，详见 [`runtime/README.md`](runtime/README.md)。

### 路径 C：纯手工 + AI 辅助

```bash
scripts/new-novel.sh my-first-novel "我的第一部小说"
```

然后阅读 [`docs/getting-started.md`](docs/getting-started.md)。5–10 分钟你就能开始让 AI 给你写第一章。

| 我想… | 看哪 |
|---|---|
| 5 分钟上手 | [`docs/getting-started.md`](docs/getting-started.md) |
| 配 LLM provider + 填 key | [`docs/setup-llm.md`](docs/setup-llm.md) |
| 在 Cursor / Claude Code 里用 | [`docs/setup-ai-client.md`](docs/setup-ai-client.md) |
| 用 `novel-cli` | [`runtime/README.md`](runtime/README.md) |
| 改某样东西（世界 / 角色 / 事件…） | [`docs/authoring/`](docs/authoring/) 按对象分篇 |
| 拿现成 AI prompt 模板 | [`docs/reference/ai-prompts-cookbook.md`](docs/reference/ai-prompts-cookbook.md) |
| 查全部规则 | [`docs/reference/rules-catalog.md`](docs/reference/rules-catalog.md) |
| 卡住 / 报错了 | [`docs/reference/faq.md`](docs/reference/faq.md) |

### 我是编排器 / SDK 开发者

阅读 [`spec/overview.md`](spec/overview.md) → [`spec/pipeline.md`](spec/pipeline.md) → [`spec/orchestrator/overview.md`](spec/orchestrator/overview.md)。

---

## 当前状态

| 阶段 | 内容 | 状态 |
|---|---|---|
| B1 | 基础规范：根文件 + spec 文档 + 全部 JSON Schema | ✅ 完成 |
| B2 | Agents / Skills / Rules / Rubrics / Prompts / Templates / 内置扩展 | ✅ 完成 |
| B3 | 编排器接口规范 + 参考示例 `examples/short-story-001/` + 测试集 | ✅ 完成 |
| L0–L2 | 短篇必需规则 / 短篇质量优化 / 长篇基础 + 内容安全 | ✅ 完成 |
| 文档 | 作者引导手册 `docs/` + 脚手架脚本 `scripts/` | ✅ 完成 |
| Runtime Phase 1 | `novel-cli` MVP：LLM 抽象 + 6 provider + Stage 0/1 + smoke test | ✅ 完成 |
| Runtime Phase 2 | 章节拆分 / Beat / Drafting / AI 自检 / HITL / 修订 / 落盘 | ✅ 完成 |
| Runtime Phase 3 | QA 终审 / 交付（`qa` + `deliver`） | ✅ 完成 |
| Runtime Phase 4（A 路径） | 各 stage 自动产 `events.jsonl` 元数据（`character_introduced` / `scene_confirmed` / `chapter_confirmed` consequences / 结局弧线终态等） | ✅ 完成 |
| Runtime Phase 4（长篇） | longform qa final（9 skill）+ incremental（ai-validation）；window 扫描 ⏳ | ✅ 部分完成 |

维护者接力与端到端实测记录：[`docs/PHASE4-HANDOFF.md`](docs/PHASE4-HANDOFF.md)。

---

## 仓库结构

```
novel-template/
├─ AGENTS.md                ★ AI 客户端协议（Cursor / Claude Code / Cline 自动读）
├─ .env.example             ★ 6 个 LLM provider 的 key 占位
├─ pyproject.toml           novel-cli 包定义
│
├─ runtime/                 ★ 可执行运行时：novel-cli（Python）
│   ├─ cli.py               入口（typer）
│   ├─ config.py / errors.py / events.py / validators.py / trace.py
│   ├─ llm/                 6 provider 适配（OpenAI 兼容 + Anthropic 原生）
│   ├─ agents/              Agent 实装（Phase 1：Stage 0/1）
│   ├─ stages/              Stage 编排
│   └─ tests/               smoke test（mock LLM）
│
├─ docs/                    ★ 面向作者的引导手册（入口）
│   ├─ getting-started.md   5-10 分钟极速上手
│   ├─ setup-llm.md         6 个 provider 拿 key 详细步骤
│   ├─ setup-ai-client.md   Cursor / Claude Code / Cline 5 步集成
│   ├─ authoring/           按对象分篇（world / characters / events / hitl …）
│   └─ reference/           prompt 集 / 规则索引 / FAQ
│
├─ scripts/                 脚手架脚本（new-novel.sh 等）
│
├─ spec/                    框架规范主体（文档 + JSON Schema）
│   ├─ overview.md          框架定位与术语表
│   ├─ pipeline.md          阶段流水线 + Gate 定义
│   ├─ extensions.md        扩展机制总览
│   ├─ extension-manifest.schema.json
│   ├─ llm-contract.md      LLM 抽象接口
│   ├─ storage-contract.md  存储抽象
│   ├─ multi-tenant.md      多项目并发
│   ├─ isolation.md         强隔离原则
│   ├─ persistence.md       文件持久化与重放
│   ├─ project-layout.md    单部小说的目录结构
│   ├─ hitl-protocol.md     人工审稿协议
│   └─ schemas/             所有数据契约
│       ├─ Project.schema.json
│       ├─ StoryBrief.schema.json
│       ├─ WorldSetting.schema.json
│       ├─ Character.schema.json
│       ├─ ...
│
├─ extensions/              内置扩展集合（B2 阶段产出）
│   ├─ character-base/
│   ├─ character-background-standard/
│   ├─ character-personality-bigfive/
│   ├─ character-personality-mbti/
│   ├─ character-appearance/
│   ├─ character-speech-habits/
│   ├─ character-arc-three-stage/
│   ├─ character-trajectory-branches/
│   ├─ style-campus-fresh/
│   ├─ style-cold-restrained/
│   └─ style-witty-colloquial/
│
├─ examples/                公开示例
│   └─ short-story-001/     《教室最后一排》校园群像短篇，骨架级全流程
│       ├─ project.json
│       ├─ bible/           世界 / 人物 / 关系 / 大纲 / 风格
│       ├─ chapters/ + beats/
│       ├─ drafts/ + manuscript/
│       ├─ state/           events.jsonl / current.json / snapshots / decisions
│       └─ reviews/         HITL 审稿会话（含 1 章完整修订过程）
│
├─ tests/                   静态校验测试（Python）
│   ├─ run_all.py
│   ├─ test_schemas.py / test_extensions.py / test_cross_ref.py / test_example.py
│   └─ fixtures/{valid,invalid}/
│
└─ my-novels/               用户的真实创作目录（已 .gitignore）
    ├─ .gitkeep
    └─ README.md            使用说明
```

`spec/orchestrator/` 提供编排器接口规范，定义如何把 spec 中的静态契约组装为可执行流水线（伪代码描述，不绑定语言）。

`my-novels/` 不被本仓库追踪。每部实际创作的小说应该是一个**独立的 git 仓库**，clone / init 在此目录下，便于分别存档而不污染模板历史。

---

## 进阶阅读

作者层面看完 [`docs/getting-started.md`](docs/getting-started.md) 即可开干。下面是给编排器 / SDK 开发者的深入材料：

1. 阅读 [`spec/overview.md`](spec/overview.md) 了解整体定位与术语。
2. 阅读 [`spec/pipeline.md`](spec/pipeline.md) 掌握阶段流水线与 Gate 机制。
3. 阅读 [`spec/project-layout.md`](spec/project-layout.md) 了解单部小说的目录结构。
4. 浏览 [`spec/schemas/`](spec/schemas/) 中的 JSON Schema 文件，理解每种数据契约。
5. 阅读 [`spec/extensions.md`](spec/extensions.md) 学会如何注册自定义 Agent / Skill / Rule。
6. 阅读 [`spec/orchestrator/overview.md`](spec/orchestrator/overview.md) 了解编排器接口契约。
7. 浏览 [`examples/short-story-001/`](examples/short-story-001/) 查看一份完整 Project 长什么样。

---

## 如何验证模板自身

仓库自带的静态校验测试（不消耗 LLM）：

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r tests/requirements.txt
python tests/run_all.py
```

通过后会看到 `ALL TESTS PASSED`。它会校验：

- 全部 17 个 JSON Schema 本身合法（Draft 2020-12 元校验）；
- 每个 schema 的 valid / invalid fixture 行为符合预期；
- 全部 extension `manifest.json` 通过 manifest schema；
- Agent ↔ Skill / Rule / Prompt 跨文件引用一致；
- `examples/short-story-001/` 整 Project 全字段校验通过 + 跨文件一致。

---

## 版本与兼容性

- 规范遵循 SemVer（详见 [`VERSIONING.md`](VERSIONING.md)）。
- 每个扩展在自己的 manifest 中声明 `specVersion` 兼容区间。
- 重大不兼容改动会在 [`CHANGELOG.md`](CHANGELOG.md) 中明确标注。

---

## 许可证

待定。在确定之前，本仓库内容默认仅供作者本人使用。
