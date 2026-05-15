# LLM 抽象接口契约

本规范不绑定任何具体的 LLM 厂商或模型。所有 Agent / Skill 都通过抽象接口调用 LLM，**调用方必须实现这套接口**，以便规范产物可以在不同模型间无缝迁移。

---

## 一、接口形态

最小集合包含两个能力：

```ts
chat(request: ChatRequest): Promise<ChatResponse>
embed(request: EmbedRequest): Promise<EmbedResponse>
```

未实现 `embed` 的运行时，会自动停用所有依赖向量检索的 Skill（如 `retrieve_style_examples`）。

---

## 二、chat 接口

### 输入：`ChatRequest`

```jsonc
{
  "messages": [
    { "role": "system",    "content": "..." },
    { "role": "user",      "content": "..." },
    { "role": "assistant", "content": "..." }
  ],
  "tier": "small | medium | large",
  "purpose": "scene-writer | director | ...",
  "temperature": 0.7,
  "topP": 0.9,
  "maxOutputTokens": 4096,
  "stop": ["\\n---"],
  "responseFormat": {
    "kind": "text | json_object | json_schema",
    "schema": { /* 当 kind=json_schema 时，附 JSON Schema */ }
  },
  "stream": false,
  "metadata": {
    "projectId": "campus-2026",
    "agentId": "scene-writer",
    "stageId": "drafting",
    "callId": "uuid-v4",
    "traceParentId": "uuid-v4-or-null"
  }
}
```

字段说明：

| 字段 | 必需 | 含义 |
|---|---|---|
| `messages` | 是 | 对话消息列表，OpenAI 兼容格式 |
| `tier` | 是 | 模型规格档：small / medium / large，由调用方映射到具体模型 |
| `purpose` | 是 | 本次调用的目的，便于路由不同模型 |
| `temperature` / `topP` / `maxOutputTokens` / `stop` | 否 | 标准生成参数 |
| `responseFormat` | 否 | 期望输出形式；`json_schema` 模式下框架会做客户端二次校验 |
| `stream` | 否 | 是否流式返回 |
| `metadata` | 是 | 用于审计、限流、链路追踪 |

### 输出：`ChatResponse`

```jsonc
{
  "content": "...",
  "role": "assistant",
  "finishReason": "stop | length | content_filter | tool_call | error",
  "usage": {
    "promptTokens": 1234,
    "outputTokens": 567,
    "totalTokens": 1801
  },
  "model": "实际使用的模型 ID（用于审计）",
  "latencyMs": 3450,
  "raw": { "...": "厂商原始 metadata，可选" }
}
```

### 流式 chat（可选）

当 `stream: true` 时，调用方应通过 AsyncIterable 返回 chunk：

```ts
type ChatChunk = {
  delta: string;
  finishReason?: "stop" | "length" | "content_filter" | "tool_call" | "error";
  usage?: ChatResponse["usage"]; // 仅最后一帧
}
```

---

## 三、embed 接口

### 输入：`EmbedRequest`

```jsonc
{
  "texts": ["...", "..."],
  "model": "embedding-1 | ...",
  "metadata": {
    "projectId": "...",
    "purpose": "style-retrieval | ..."
  }
}
```

### 输出：`EmbedResponse`

```jsonc
{
  "vectors": [[0.01, ...], [...]],
  "dim": 1024,
  "model": "实际使用的模型 ID",
  "usage": { "tokens": 12345 }
}
```

---

## 四、tier（规格档）的语义

| tier | 适用场景 | 期望特征 |
|---|---|---|
| `small` | CharacterVoicer、ContinuityChecker、StyleAuditor 等高频小任务 | 低延迟、低成本，可接受较弱推理 |
| `medium` | SceneWriter、BeatPlanner、ChapterSplitter | 长上下文、写作能力均衡 |
| `large` | Director、PlotArchitect、QA 终审 | 强推理、强结构化能力 |

调用方在自己的 LLM 客户端实现中维护一份 `tier → model` 的映射，并可在 `project.json.llm.tiers` 中按 Project 覆盖。

---

## 五、`responseFormat: json_schema` 的行为约定

许多 Agent 要求 LLM 直接输出严格符合某 schema 的 JSON。框架对这种情况的处理是：

1. 调用方应优先使用 LLM 厂商提供的 `response_format: json_schema` 等结构化输出能力；
2. 若厂商不支持，回退为"在 prompt 末尾追加 schema + 严格指令 + 解析后校验"；
3. 客户端必须用本规范声明的 schema 做**二次校验**：校验失败则进入重试（最多 2 次），仍失败抛出结构化错误。

任何 `responseFormat = json_schema` 的调用都必须在 `request.responseFormat.schema` 中传入完整 schema（可以是 `spec/schemas/` 下文件的内联拷贝或 `$ref`）。

---

## 六、错误模型

LLM 调用可能失败。运行时应将所有错误归一化为：

```jsonc
{
  "code": "LLM_TIMEOUT | LLM_RATE_LIMIT | LLM_AUTH | LLM_CONTENT_FILTER | LLM_PARSE | LLM_SCHEMA | LLM_UNKNOWN",
  "message": "可读说明",
  "retryable": true,
  "raw": { /* 厂商原始错误 */ }
}
```

Agent 在收到 `retryable=true` 错误时按其内部重试策略处理；不可重试错误向上抛出。

---

## 七、限流与并发

调用方应支持：

- 每 `purpose` 单独的 QPS / TPM 限制；
- 每 Project 全局并发上限（`project.json.runtime.maxConcurrentLlmCalls`，默认 4）；
- 全局 token 预算（`project.json.runtime.tokenBudget`，默认无限制）。

超额时调用应等待或返回 `LLM_RATE_LIMIT` 错误。

---

## 八、审计与可追溯

每次 LLM 调用都应记录：

- `metadata.callId`、`agentId`、`stageId`、`projectId`、`traceParentId`；
- 完整的 `messages`、`response.content`、`usage`、`latencyMs`、`model`。

若 `project.json.trace.enabled = true`，运行时应把每次调用的完整记录写入 `<projectRoot>/trace/<date>/<agent>/<callId>.json`。默认值为 `false`。

---

## 九、敏感内容处理

- 调用方应将厂商 content filter 触发归一化为 `LLM_CONTENT_FILTER` 错误，并附 `triggeredCategories`。
- Director Agent 收到此错误后可决定：换 tier、改写 prompt、跳过该段或交由人类处理。

---

## 十、最小实现示例（伪代码）

下面给一个最小的 OpenAI-Compatible 客户端骨架，仅供参考（调用方自行实现）：

```ts
async function chat(request: ChatRequest): Promise<ChatResponse> {
  const model = resolveModel(request.tier, request.purpose);
  const startedAt = Date.now();
  try {
    const raw = await openai.chat.completions.create({
      model,
      messages: request.messages,
      temperature: request.temperature,
      top_p: request.topP,
      max_tokens: request.maxOutputTokens,
      stop: request.stop,
      response_format: mapResponseFormat(request.responseFormat),
    });
    return {
      content: raw.choices[0].message.content,
      role: "assistant",
      finishReason: raw.choices[0].finish_reason,
      usage: {
        promptTokens: raw.usage.prompt_tokens,
        outputTokens: raw.usage.completion_tokens,
        totalTokens: raw.usage.total_tokens,
      },
      model,
      latencyMs: Date.now() - startedAt,
      raw,
    };
  } catch (e) {
    throw normalizeError(e);
  }
}
```

---

## 十一、版本兼容

本契约自身遵循 SemVer。本文当前版本：`0.1.0`。当 chat / embed 接口发生破坏性变更时，将释出新的契约版本，调用方按需迁移。
