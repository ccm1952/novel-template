# LLM 接入指南

> 教你如何拿到 API key、填入 `.env`，让 `novel-cli` 或 Cursor / Claude Code 等 AI 客户端能调用模型。

适用于本仓库的两种使用方式：

1. **CLI 用户**：用 `novel-cli` 跑流水线 → 需要把 key 填进 `.env`
2. **AI 客户端用户**（Cursor / Claude Code / Cline / Cherry Studio…）→ 客户端自己管 key，**你通常不需要填 `.env`**

> 当前仓库支持的 6 个 provider：**DeepSeek / 通义 Qwen / 智谱 GLM / Moonshot Kimi / OpenAI / Anthropic**。其中前 5 个走 OpenAI 兼容协议（一份代码全打通），Anthropic 走原生协议。

---

## 一、最快路径（推荐起步）

**DeepSeek** 是国内可直连、价格便宜、写作质量足够的首选。

```bash
cd /Users/chen/Desktop/Dev/novel-template
cp .env.example .env
```

编辑 `.env`：

```bash
NOVEL_DEFAULT_PROVIDER=deepseek
DEEPSEEK_API_KEY=sk-你刚拿到的-key
```

完成。其余 provider 留空即可。

---

## 二、6 个 provider 拿 key 步骤

### 2.1 DeepSeek（推荐）

| 项 | 内容 |
|---|---|
| 注册 | <https://platform.deepseek.com/> |
| 拿 key | 控制台 → API Keys → Create new |
| Key 格式 | `sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx` |
| Base URL | `https://api.deepseek.com/v1` |
| 推荐模型 | `deepseek-chat`（日常）/ `deepseek-reasoner`（关键 stage） |
| 价格 | 极便宜，缓存命中价更低，跑 1 部 7000 字短篇约 0.5-2 元 |
| 国内可访问 | ✓ |

`.env` 填法：

```bash
NOVEL_DEFAULT_PROVIDER=deepseek
DEEPSEEK_API_KEY=sk-...
```

### 2.2 阿里通义 Qwen（DashScope 兼容模式）

| 项 | 内容 |
|---|---|
| 注册 | <https://dashscope.console.aliyun.com/> |
| 拿 key | API-KEY 管理 → 创建新的 API-KEY |
| Key 格式 | `sk-xxxxxxxxxxxxxxxxxxxxxxxx` |
| Base URL | `https://dashscope.aliyuncs.com/compatible-mode/v1` |
| 推荐模型 | `qwen-plus`（默认）/ `qwen-max`（关键 stage） |
| 价格 | 中等，新用户有大额免费 token |
| 国内可访问 | ✓ |

```bash
NOVEL_DEFAULT_PROVIDER=qwen
QWEN_API_KEY=sk-...
```

### 2.3 智谱 GLM

| 项 | 内容 |
|---|---|
| 注册 | <https://open.bigmodel.cn/> |
| 拿 key | 控制台 → API Keys |
| Key 格式 | `xxxxxxxx.xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx`（点分两段） |
| Base URL | `https://open.bigmodel.cn/api/paas/v4` |
| 推荐模型 | `glm-4-air`（默认）/ `glm-4-plus`（关键 stage） |
| 国内可访问 | ✓ |

```bash
NOVEL_DEFAULT_PROVIDER=zhipu
ZHIPU_API_KEY=...
```

### 2.4 Moonshot Kimi

| 项 | 内容 |
|---|---|
| 注册 | <https://platform.moonshot.cn/> |
| 拿 key | 用户中心 → API Key 管理 |
| Key 格式 | `sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx` |
| Base URL | `https://api.moonshot.cn/v1` |
| 推荐模型 | `moonshot-v1-32k` / `moonshot-v1-128k`（长文本） |
| 国内可访问 | ✓ |
| 适合 | 长上下文场景（128k） |

```bash
NOVEL_DEFAULT_PROVIDER=moonshot
MOONSHOT_API_KEY=sk-...
```

### 2.5 OpenAI

| 项 | 内容 |
|---|---|
| 注册 | <https://platform.openai.com/> |
| 拿 key | API → API keys → Create new secret key |
| Key 格式 | `sk-proj-...` 或 `sk-...` |
| Base URL | `https://api.openai.com/v1` |
| 推荐模型 | `gpt-4o-mini` / `gpt-4o` / `gpt-5`（如已开通） |
| 国内可访问 | ✗（需翻墙；或走 OpenRouter / SiliconFlow / Azure 等代理） |
| 价格 | 中-高 |

```bash
NOVEL_DEFAULT_PROVIDER=openai
OPENAI_API_KEY=sk-...
```

> 如果你用的是 **OpenRouter** 或 **SiliconFlow** 等代理服务，把 `OPENAI_BASE_URL` 改成它们的 endpoint 即可继续用 OpenAI provider 配置。

### 2.6 Anthropic Claude

| 项 | 内容 |
|---|---|
| 注册 | <https://console.anthropic.com/> |
| 拿 key | Settings → API Keys |
| Key 格式 | `sk-ant-...` |
| Base URL | `https://api.anthropic.com` |
| 推荐模型 | `claude-haiku-4-5` / `claude-sonnet-4-5` / `claude-opus-4-5` |
| 国内可访问 | ✗（需翻墙） |

```bash
NOVEL_DEFAULT_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...
```

---

## 三、同时配置多个 provider

完全允许、推荐。`novel-cli` 在每次 Agent 调用时按 **purpose × tier** 选 provider，未配置的会回落到 `NOVEL_DEFAULT_PROVIDER`。

策略：

| 你想优化 | 怎么配 |
|---|---|
| 总成本 | 全部 tier 都用 DeepSeek |
| 关键 stage 质量 | small/medium 用 DeepSeek，large 用 OpenAI / Anthropic |
| 长上下文 | medium / large 用 Moonshot 128k 或 Qwen Long |
| 中文文学性 | small / medium 用 Qwen，large 用 DeepSeek-reasoner |

精细映射用 `project.json.llm.tiers`（见 [`docs/authoring/project-setup.md`](authoring/project-setup.md) §3.7）。

---

## 四、Cursor / Claude Code / Cline 用户

**你不需要填 `.env`**。这些 AI 客户端自己管模型。

你只需要：

1. 在 Cursor / Claude 客户端里填好它们自己的 LLM key（按客户端文档）
2. 把本仓库打开
3. 让客户端读 [`AGENTS.md`](../AGENTS.md) + [`docs/getting-started.md`](getting-started.md)
4. 跟它说：「按 AGENTS.md 帮我写一部小说」

详见 [`setup-ai-client.md`](setup-ai-client.md)。

---

## 五、本地模型（Ollama / LM Studio）

支持。两者都暴露 OpenAI 兼容接口。设置：

```bash
NOVEL_DEFAULT_PROVIDER=openai
OPENAI_API_KEY=ollama                       # 任意非空字符串
OPENAI_BASE_URL=http://localhost:11434/v1   # Ollama 默认
OPENAI_MODEL_SMALL=qwen2.5:7b
OPENAI_MODEL_MEDIUM=qwen2.5:14b
OPENAI_MODEL_LARGE=qwen2.5:72b
```

LM Studio 用 `http://localhost:1234/v1`。

> 本地小模型对**结构化 JSON 输出**支持参差。如果章节写作质量明显下滑，把 large tier 切回云端 provider。

---

## 六、Key 安全

- `.env` 已被 `.gitignore` 屏蔽，不会被提交。
- key 仅本机使用，本仓库**不向任何远端上传 key**。
- 如怀疑 key 泄漏，立刻去对应 provider 控制台 revoke。

---

## 七、常见报错

| 报错 | 原因 | 修复 |
|---|---|---|
| `LLM_AUTH` | key 错或失效 | 去 provider 控制台确认 |
| `LLM_RATE_LIMIT` | 触发限流 | 等几秒重试；或换 provider |
| `Connection refused` / `timeout` | 网络问题 / Base URL 错 | 检查 `*_BASE_URL`；翻墙问题 |
| `LLM_CONTENT_FILTER` | provider 内容安全策略拦截 | 改 prompt / 降 sensitivityLevel / 换 provider |
| `LLM_SCHEMA` | LLM 输出 JSON 不符合 schema | 已自动重试 2 次；仍失败说明模型太弱，换 tier |

---

## 八、下一步

- 验证 key 可用：`novel-cli doctor`（runtime 实装后启用）
- 创建第一个项目：跟着 [`getting-started.md`](getting-started.md)
