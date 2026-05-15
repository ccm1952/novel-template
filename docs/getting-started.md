# 快速上手

面向**作者**的 5–10 分钟上手指南。读完你会知道：

- 这个模板能为你做什么 / 不能为你做什么
- 怎么从零创建一部新小说
- 你和 AI 各自负责哪一段
- 想改世界 / 人物 / 事件时，该改哪个文件 / 该跟 AI 说什么

> 偏好深入了解契约的话，看 [`spec/overview.md`](../spec/overview.md)。本指南只讲创作。

---

## 一、这是什么

`novel-template` 是一个**写作流水线规范**，不是写作软件。它定义了：

- 一部小说应该有哪些文件（`bible/` / `chapters/` / `state/` …）
- 每个阶段（立项 → 准备 → 章节拆分 → 写作 → 自检 → 人工审稿 → 终审 → 交付）应该做什么
- 一支 AI（Cursor、Claude、自建编排器都行）应该按什么顺序调用哪些 Agent
- 哪些规则一旦触犯必须改（硬规则），哪些算扣分项（软规则）

**真正写作的是 AI** —— 你的工作是：

1. 把模板复制成一个独立的项目（一行脚本）
2. 用自然语言告诉 AI 故事的种子
3. 在每个章节落盘前**人工审稿**一次

---

## 二、目录速览（仓库本身）

```
novel-template/
├── docs/                <- 你在这里
├── spec/                <- 规范本体（schema / agents / rules / skills / orchestrator）
├── extensions/          <- 内置扩展（人格 / 风格 / 弧线…）
├── examples/short-story-001/   <- 完整示例项目（《教室最后一排》）
├── templates/           <- 人类可读模板（story-bible / revision-brief…）
├── tests/               <- 静态校验测试
├── scripts/             <- 脚手架脚本
└── my-novels/           <- ★ 你的小说放这里（不会被本仓库追踪）
```

你**只写** `my-novels/<your-novel>/` 里的内容；其他目录是只读的。

---

## 三、最短路径（10 分钟）

### Step 1 · 创建项目骨架

```bash
cd /Users/chen/Desktop/Dev/novel-template
scripts/new-novel.sh my-first-novel "我的第一部小说"
```

脚本会：
- 在 `my-novels/my-first-novel/` 下创建 `spec/project-layout.md` 定义的最小骨架；
- 生成最小可用的 `project.json`；
- `git init` 一个**独立仓库**（与模板仓库解耦，方便单独存档）。

### Step 2 · 让 AI 帮你定故事种子

打开任何能调用本模板的 AI 工作台（如 Cursor），告诉它：

> 我新建了 `my-novels/my-first-novel/`。请按 `spec/agents/intake.md` 担任 IntakeAgent，
> 跟我聊一下故事种子，把结果落地为 `bible/story-brief.json`（对照 `spec/schemas/StoryBrief.schema.json`）。
> 我的初步想法：**校园群像短篇，三个高三学生的最后一个月**。

> 拿不准 prompt 怎么写？见 [`reference/ai-prompts-cookbook.md`](reference/ai-prompts-cookbook.md)。

### Step 3 · 准备故事圣经（Bible）

故事种子定下来后，让 AI 按 `spec/pipeline.md` 的 **Stage 1 · preparation** 一步步推进：

1. WorldBuilder → 写 `bible/world.json`
2. CharacterDesigner → 写 `bible/characters/ch-001.json` 等
3. PlotArchitect → 写 `bible/outline.json`
4. StyleCurator → 写 `bible/style.json`（或直接 `"style": "ext.style.campus-fresh"`）
5. （AI 自动写）`bible/relationships.json`

完成后，先跟 AI 来一句：

> 我要 review Story Bible。请用 `templates/story-bible.tmpl.md` 的格式给我整体梳理一遍。

**你过一遍，没问题再进下一步。** 这是除了章节级 HITL 之外，最关键的一道人工口子。

### Step 4 · 章节拆分

```
我同意进入 Stage 1.5。请按 spec/agents/chapter-splitter.md 拆章节，
写入 chapters/chapters.json。短篇 3-6 章即可。
```

### Step 5 · 一章一章写

对每一章重复：

```
请按 Stage 2-3.5 完成 ch-ep01。
完成 AI 自检后停下，把 review-session.json 模板准备好，交给我审稿。
```

### Step 6 · 你来审稿（HITL）

打开 `drafts/ch-ep01/`：

- `scene-01.draft.md` 等 → 这是 AI 写的草稿
- `ai-validation.json` → AI 自检报告
- `review-session.json` → 你跟 AI 的讨论记录

不满意的地方有三种动作：

- **讨论**：「这一段苏倩的语气太兴奋了，跟她的 INFP 设定不符。」
- **要求修订**：「请把 scene-02 第三段重写，从林晓视角，多用动作少用心理。」
- **接受**：「整章 OK，落盘。」

落盘后，整章进入 `manuscript/`，并自动写入 `state/events.jsonl`。

### Step 7 · 终审 + 交付

全部章节确认后：

```
请进入 Stage 5（qa）。跑 continuity / style / pacing 三个全文检查，
出 qa/final-report.md。如果通过，进 Stage 6 交付。
```

---

## 四、你和 AI 的分工

| 谁负责 | 做什么 |
|---|---|
| **你** | 给故事种子、人工 review Bible、章节级审稿、最终接受 |
| **AI** | 把种子展开成 Bible、拆章节、写场景、自检、按你的反馈修订 |
| **模板** | 提供 schema 校验 / 规则触发 / 状态机推进 / 事件源持久化 |

**AI 永远不能跳过 HITL**：`project.json.hitl.enabled` 默认 `true`，每个章节都会停下来等你。

---

## 五、想改某样东西，该看哪一篇

| 你想做的事 | 看哪篇 |
|---|---|
| 修改 `project.json`（章节粒度 / LLM 分层 / runtime 阈值…） | [`authoring/project-setup.md`](authoring/project-setup.md) |
| 改世界设定（场景 / 禁忌 / 旅行路线…） | [`authoring/world.md`](authoring/world.md) |
| 添加 / 修改角色（性格 / 目标 / 弧线…） | [`authoring/characters.md`](authoring/characters.md) |
| 调整角色之间的关系矩阵 | [`authoring/relationships.md`](authoring/relationships.md) |
| 改大纲 / 加副线 | [`authoring/outline-and-subplots.md`](authoring/outline-and-subplots.md) |
| 重新拆分章节 / 调整 Beats / 改场景 | [`authoring/chapters-and-beats.md`](authoring/chapters-and-beats.md) |
| 手动追加一条事件（幕后发生 / 时间跳跃…） | [`authoring/events.md`](authoring/events.md) |
| 换风格 / 微调风格画像 | [`authoring/style.md`](authoring/style.md) |
| 想理解 / 自定义 HITL 流程 | [`authoring/hitl.md`](authoring/hitl.md) |
| 启用 / 禁用 / 切换 / 自写扩展 | [`authoring/extensions.md`](authoring/extensions.md) |
| 想拿到「常用 AI prompt 模板」 | [`reference/ai-prompts-cookbook.md`](reference/ai-prompts-cookbook.md) |
| 想看「都有哪些规则」 | [`reference/rules-catalog.md`](reference/rules-catalog.md) |
| 写作中卡住 / 报错了 | [`reference/faq.md`](reference/faq.md) |

---

## 六、两条心法

### 心法 1：永远先拿示例对照

`examples/short-story-001/` 是一份**字段全齐 + 跨文件对得上**的标杆。你写任何文件之前，先打开它对应的位置看一眼。`tests/test_example.py` 保证它的格式永远是合法的。

### 心法 2：让 AI 自己改 JSON，但你看着

模板里所有 `*.json` 都有对应的 `spec/schemas/*.schema.json`。你不必手动写 JSON，可以让 AI 写完后说：

> 这一份请按 `spec/schemas/<对应文件>.schema.json` 自检过再给我。

校验出错的 AI 会自己改。**你的注意力应该花在「故事好不好」，不是「字段拼错没」**。

---

## 七、自检一下当前模板是不是好的

跑一次仓库自带的静态校验：

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r tests/requirements.txt
python tests/run_all.py
```

看到 `ALL TESTS PASSED` 说明模板本身没有损坏，可以放心用。

---

## 八、读完这篇之后

- 路径 A（轻量）：直接开干，遇到不会写的字段时翻 [`authoring/*.md`](authoring/)。
- 路径 B（系统）：先依次读 [`authoring/project-setup.md`](authoring/project-setup.md) → [`authoring/world.md`](authoring/world.md) → [`authoring/characters.md`](authoring/characters.md) → [`authoring/outline-and-subplots.md`](authoring/outline-and-subplots.md) → [`authoring/chapters-and-beats.md`](authoring/chapters-and-beats.md) → [`authoring/hitl.md`](authoring/hitl.md)，再开工。

祝写作顺利。
