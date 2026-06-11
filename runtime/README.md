# runtime/ — novel-cli 运行时

> novel-template 的 **可执行** 运行时。让作者填好 LLM key 之后能用 `novel-cli` 跑流水线，不必自己写代码。

规范层（`spec/` / `extensions/` / `templates/` / `examples/`）是契约 + 静态资产；本目录是这些契约的一个**最小参考实现**。

> **维护者**：Phase 1–3 + B 路径（`backfill-events`）+ **A 路径（各 stage 自动产元数据事件）** 均已完成；121 个 runtime 测试 + `python tests/run_all.py` 通过。接力历史、端到端实测与后续候选方向见 [`../docs/PHASE4-HANDOFF.md`](../docs/PHASE4-HANDOFF.md)。

---

## 一、当前进度（Phase 1–3 + Phase 4 A 路径）

| 命令 | 状态 |
|---|---|
| `novel-cli init` | ✅ 交互式 .env 向导 |
| `novel-cli doctor` | ✅ 检查 provider 配置 |
| `novel-cli new` | ✅ 创建新项目（最小骨架 + 独立 git 仓库） |
| `novel-cli intake` | ✅ Stage 0：从文本生成 StoryBrief |
| `novel-cli prepare` | ✅ Stage 1：World / Characters / Outline / Style 一次跑完 |
| `novel-cli snapshot` | ✅ 重放 events.jsonl |
| `novel-cli events` | ✅ 查看事件流 |
| `novel-cli validate` | ✅ 全项目 schema 校验 |
| `novel-cli split` | ✅ Stage 2.A：StoryOutline → Chapter[]（`--author-only` 仅校验手写章表） |
| `novel-cli validate-chapters` | ✅ 作者驱动章表校验 |
| `novel-cli import-brief` | ✅ 从 `bible/author-brief.json` 导入总表 |
| `novel-cli beats` | ✅ Stage 2.B：Chapter → Beat[]（status→BEATS_AWAITING_HUMAN） |
| `novel-cli review-beats` | ✅ Stage 2.B′：确认 Beat 规划（→ BEATS_READY） |
| `novel-cli chapter` | ✅ Stage 2.C+2.D：drafting + 自动 ai-validation（需 BEATS_READY） |
| `novel-cli validate-chapter` | ✅ Stage 2.D：单独跑章节 AI 自检 |
| `novel-cli review --mode repl\|editor\|stop\|resume` | ✅ Stage 2.E：HITL 三模式 |
| `novel-cli revise` | ✅ Stage 2.F：按 RevisionBrief 修订（auto 粒度） |
| `novel-cli persist` | ✅ Stage 2.G：CONFIRMED 章节 → manuscript/ |
| `novel-cli qa [--use-llm-director] [--deep]` | ✅ Stage 5：全文终审（程序化判官 + 可选 LLM 增强） |
| `novel-cli deliver` | ✅ Stage 6：4 文件交付（story / character-sheet / timeline / relationship-graph） |
| `novel-cli backfill-events [--dry-run]` | ✅ 老项目兜底：补齐跨章 metadata 事件（**新项目通常不需要**） |
| 长篇 longform-continuity-auditor（qa final） | ✅ 9 个程序化 skill；`qa --longform-llm` 可选 LLM 补漏 |
| 长篇 incremental（validate-chapter / chapter 后） | ✅ 合并进 `ai-validation` + `drafts/<ch>/longform-incremental.json` |
| 长篇 window 扫描 | ✅ persist 每 N 章触发 + `window-audit` |
| `chapter-batch` | ✅ 批量章节流水线 |
| 规则双通道（写前 inject + 写后 check_writing_directives） | ✅ |
| 章内场景链（prior scene + beat hook + intra_chapter 校验） | ✅ |

**章节状态机**（在 `chapters/chapters.json` 中维护）：

```
PLANNED ──beats──→ BEATS_AWAITING_HUMAN ──review-beats──→ BEATS_READY ──chapter──→ DRAFTING_DONE
        ──validate──→ AI_VALIDATED ──review accept──→ CONFIRMED ──persist──→ PERSISTED
        ──review request_revision──→ HUMAN_REQUESTED_REVISION ──revise──→ DRAFTING_DONE  (循环)
```

---

## 二、5 分钟上手

```bash
cd /Users/chen/Desktop/Dev/novel-template

# 1) 创建虚拟环境并安装
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# 2) 配置 key（交互式向导；推荐先选 DeepSeek）
novel-cli init

# 3) 验证配置
novel-cli doctor

# 4) 创建项目
novel-cli new my-first-novel "（暂定）十八岁的夏天"

# 5) 立项
novel-cli intake my-first-novel
# 多行粘贴你的故事种子，Ctrl+D 提交

# 6) 准备 Bible
novel-cli prepare my-first-novel

# 7) 自检
novel-cli validate my-first-novel
novel-cli snapshot my-first-novel
novel-cli events my-first-novel -n 5
```

---

## 三、目录

```
runtime/
├── cli.py               入口（typer）
├── config.py            .env / project.json / 路径加载
├── errors.py            归一化错误类
├── validators.py        JSON Schema 二次校验 + JSON 提取
├── events.py            events.jsonl 追加 + replay → WorldSnapshot
├── trace.py             LLM 调用审计（按 .env / project.trace 切换）
├── llm/
│   ├── base.py          ChatRequest / ChatResponse 等契约类型
│   ├── client.py        LLMClient：dispatch + 重试 + trace
│   ├── openai_compat.py OpenAI 兼容协议（OpenAI / DeepSeek / Qwen / 智谱 / Moonshot / Ollama / ...）
│   ├── anthropic_native.py
│   └── tier_map.py      (tier, purpose) → (provider, model)
├── agents/
│   ├── _base.py         BaseAgent（prompt 拼装 + schema 自纠重试 + envelope 注入）
│   ├── intake.py        Stage 0
│   ├── world_builder.py / character_designer.py / plot_architect.py / style_curator.py
│   ├── chapter_splitter.py / beat_planner.py   Stage 2.A / 2.B
│   ├── scene_writer.py / character_voicer.py    Stage 2.C
│   ├── continuity_checker.py / style_auditor.py Stage 2.D
│   └── reviser.py                                Stage 2.F
├── stages/
│   ├── intake.py / preparation.py               Stage 0 / 1
│   ├── chapter_split.py / beat_planning.py      Stage 2.A / 2.B
│   ├── drafting.py / ai_validation.py           Stage 2.C / 2.D
│   ├── review_form.py / _session.py             HITL 渲染 / 会话状态机（无 LLM）
│   ├── review.py                                Stage 2.E（repl / editor / stop / resume）
│   ├── revision.py                              Stage 2.F
│   ├── persist.py                               Stage 2.G（manuscript/ 落盘）
│   ├── qa.py                                    Stage 5（程序化判官 + 可选 LLM Director / Deep）
│   ├── deliver.py                               Stage 6（4 文件交付，纯程序化）
│   └── _chapter_state.py                        章节状态机 helper
├── skills/
│   ├── deterministic.py    length_check / dialog_ratio_check
│   ├── llm_based.py        detect_continuity_issues / score_text_style 包装
│   └── cross_chapter.py    Stage 5 4 个跨章 skill（全程序化）
└── tests/
    ├── conftest.py         mock LLM + 临时项目 fixture
    ├── test_config.py / test_validators.py
    ├── test_smoke.py       intake + 事件回放 + schema 修复重试
    ├── test_skills.py      length / dialog ratio + ref 归一化
    ├── test_review.py      review-form round-trip + ReviewSession + issues→brief
    ├── test_revision.py    粒度判定 + scene id 解析 + 字数约束
    ├── test_chapter_state.py        状态机 helper + persist 端到端
    ├── test_phase2_smoke.py         mock LLM 跑完整 split→persist（含 scene_confirmed / 弧线事件断言）
    ├── test_cross_chapter_skills.py 4 个跨章 skill 单元测试
    ├── test_qa_stage.py             qa 集成（pass/fail/阈值/Director/Deep）
    ├── test_deliver_stage.py        deliver 4 个产物 + 前置校验
    ├── test_preparation_emits_character_introduced.py
    ├── test_drafting_emits_scene_confirmed.py
    ├── test_review_emits_arc_events.py
    ├── test_qa_rematerializes_snapshot.py
    └── test_backfill_stage.py       backfill 幂等 + core/modules 物化
```

当前 `pytest runtime/tests/ -q`：**121 passed**（见根目录 README「当前状态」）。

---

## 四、设计要点

### 4.1 LLM 抽象（spec/llm-contract.md 实现）

- 两套 adapter：`OpenAICompatAdapter`（5 个 provider 走这里）+ `AnthropicAdapter`
- 任何兼容 OpenAI Chat Completions 协议的服务都能直接用 `openai_compat`（Ollama / LM Studio / vLLM / OpenRouter / SiliconFlow / ...）
- `(tier, purpose) → (provider, model)` 由 `tier_map.py` 解析：
  1. `project.json.llm.providerByPurpose.<purpose>` 显式 override（runtime 引入的扩展字段）
  2. `project.json.llm.providerByTier.<tier>`
  3. `.env` 的 `NOVEL_DEFAULT_PROVIDER`
- 错误归一化为 7 类：`LLM_AUTH` / `LLM_RATE_LIMIT` / `LLM_TIMEOUT` / `LLM_CONTENT_FILTER` / `LLM_PARSE` / `LLM_SCHEMA` / `LLM_UNKNOWN`

### 4.2 Agent 模式

每个 Agent 就 3 步：
1. 从 `spec/prompts/<agent>.system.md` 读 prompt 模板，做 `{{var}}` 替换
2. 调 `LLMClient.chat`
3. `parse_json_from_llm` → `validate_or_raise`（按 `spec/schemas/<schema>.schema.json`）

schema 校验失败时 BaseAgent 会**自动让 LLM 修复一次**（spec/llm-contract.md 第五节定义的行为）。

### 4.3 事件源（spec/orchestrator/event-replay.md 实现）

- `events.jsonl` 只追加，永不修改
- `replay(project_root)` 全量重放出最新 `WorldSnapshot`
- 支持 consequence ops：`set / merge / add / remove / inc / mul / relation_update`
- `state/current.json` 是物化快照（缓存）

MVP 不做增量物化 / hash_snapshot —— 短篇全量重放成本可忽略。

### 4.4 配置取舍

- key 只走 `.env`（git-ignore），不存数据库、不发任何远端
- `project.json.runtime.trace.enabled = true` 时按 spec/llm-contract.md 第八节落 trace 文件
- `project.json.hitl.enabled = true`（默认）→ 章节级 HITL 已实装（`review` / `revise`）

---

## 五、开发

```bash
pip install -e ".[dev]"
pytest runtime/tests/ -v       # smoke + 单测
python tests/run_all.py        # 模板静态测试（不能因 runtime 改动而退化）
ruff check runtime/            # lint（可选）
```

加新 provider 的步骤（如要加 Gemini）：

1. 在 `config.py` 的 `ALL_PROVIDERS / DEFAULT_BASE_URLS / DEFAULT_MODELS / PROVIDER_PROTOCOL` 中加条
2. 在 `llm/` 下加一个 `gemini_native.py` 实现 `chat` / `embed`
3. 在 `llm/client.py` 中按 `provider.protocol` 路由
4. `.env.example` 增加占位

加新 Agent / Stage：参考 `agents/intake.py` + `stages/intake.py` 复刻。

---

## 六、短篇一条龙示例（split → deliver）

```bash
# 已有 prepare 跑完的 project=001：
novel-cli split 001                              # outline → chapters/chapters.json（status=PLANNED）
novel-cli beats 001 ch-ep01                      # → beats/ch-ep01.json（status=BEATS_AWAITING_HUMAN）
novel-cli review-beats 001 ch-ep01 --accept      # → BEATS_READY 后方可 chapter
novel-cli chapter 001 ch-ep01                    # 逐 scene 生成 + 自动 ai-validation（status=DRAFTING_DONE → AI_VALIDATED）

# 人工 review 三选一：
novel-cli review 001 ch-ep01 --mode repl         # 终端 REPL（默认）
novel-cli review 001 ch-ep01 --mode stop         # 写 review-form.md，编辑器改完再 resume
novel-cli review 001 ch-ep01 --mode resume

# 若选了 request_revision：
novel-cli revise 001 ch-ep01                     # 修订（自动归档旧版到 drafts/<ch>/revisions/v<N>/）
novel-cli validate-chapter 001 ch-ep01 --force   # 重新跑 AI 自检

# 通过 + 接受后：
novel-cli persist 001 ch-ep01                    # → manuscript/ch-ep01.md + INDEX.md

# 全部章节 PERSISTED 后，跑全文终审 + 交付：
novel-cli qa 001                                 # 程序化判官（零 LLM 调用）
novel-cli qa 001 --use-llm-director              # 加 LLM 增强 retryHint（+ 1 次 large 调用）
novel-cli qa 001 --deep                          # 加全文跨章一致性扫描（+ 1 次 large 调用）

novel-cli deliver 001                            # → delivery/{story,character-sheet,timeline,relationship-graph}.md
```

### 自动事件 vs 老项目 backfill

**从零起的新项目**（A 路径之后）：`prepare` 发 `character_introduced`；`drafting` 发带 consequences 的 `scene_confirmed`；`review accept` 发带 consequences 的 `chapter_confirmed`；结局章 accept 另发 `character_attribute_change` 弧线终态。一般**无需** `backfill-events` 即可让 `qa` 拿到完整 snapshot（见 HANDOFF 文档 `my-novels/004` 实测）。

**早期项目**（A 路径之前跑出来的）：若 `qa` 仍报「结局节点未完成」「主角未触达」等，用 backfill 一次性补齐：

```bash
novel-cli backfill-events 001 --dry-run     # 先看会补什么
novel-cli backfill-events 001               # 实际补 + 重建 state/current.json
novel-cli qa 001 --force                    # 重新跑 qa
```

会补：`character_introduced`、`project_milestone`（推进 completedChapterIds/completedOutlineNodeIds）、`character_attribute_change`（按 outline.ending）、未关闭伏笔等。**append-only** + 幂等。

## 七、qa 阈值配置

| 配置 | 优先级 | 类型 |
|---|---|---|
| `NOVEL_QA_THRESHOLD` 环境变量 | 最高 | 浮点 0-1 |
| `project.json.runtime.qaThreshold` | 次之 | 浮点 0-1 |
| 默认值 | 兜底 | `0.80` |

通过条件硬性 3 条（任一不满足即 fail）：
1. `criticalCount == 0`
2. `score.overall ≥ 阈值`
3. 结局闭合（`outline.ending.nodeId` ∈ `state/current.json.completedOutlineNodeIds`）

## 八、已知限制与后续方向

- **主题表达**：`qa` 中该维度仍为静态 0.85，尚未接 LLM 判断。
- **长篇**：`longform-continuity-auditor` + 窗口扫描未实装（短篇 3–6 章不阻塞）。
- **Event kind**：`character_attribute_change` 等在 runtime 已广泛使用，但 `spec/schemas/Event.schema.json` 的 `kind` enum 尚未完全对齐（见 HANDOFF §9 方向 B）。
- **场景字数**：LLM 常超 `beat.expectedWords`，`qa` 可能报 `internal-length-check`（写作质量，非事件流问题）。
- **relationship-graph**：交付产物为最终态 mermaid；按时间多帧可视化留待后续。

CLI 与 AI 客户端（[`../AGENTS.md`](../AGENTS.md)）**两条路径可并存**：前者工业化跑量，后者灵活改稿与 spec 演化。
