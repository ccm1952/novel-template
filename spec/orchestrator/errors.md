# 错误码与重试策略

本文档规范编排器内部的错误分类、错误码、重试策略与升级规则。

---

## 1. 错误层级

```
RecoverableError                  非致命：可重试 / 可降级
├─ LLMTransientError              LLM 临时失败（429 / 5xx / timeout）
├─ OutputParseError               LLM 返回非合法 JSON
├─ OutputValidationError          schema 校验失败
├─ SelfCheckError                 自检不通过
└─ GateFailure                    Gate 给出 pass=false

UnrecoverableError                致命：不重试，必须 abort 或抛给调用方
├─ InputValidationError           上游传入的输入不符合 schema
├─ ExtensionLoadError             扩展加载失败（manifest 错误 / 依赖缺失 / 冲突）
├─ IntegrityError                 events.jsonl 损坏 / hash 不一致
├─ StorageError                   写盘失败 / 锁失败 / 磁盘满
└─ LLMPermanentError              4xx 非 429 / API Key 无效 / 模型不存在

ControlSignal                     非错误，但中断流程
├─ AbortedByUser
├─ EscalateToHumanRequested
└─ DeadlineExceeded               超过 project.runtime.tokenBudget / wallClock
```

每个错误都应附带：

- `code`：稳定的字符串错误码（见下表）
- `message`：中文消息
- `cause`：原始异常（可选）
- `details`：错误特有的诊断字段

---

## 2. 错误码表

| code | 类 | 含义 |
|---|---|---|
| `LLM_RATE_LIMITED` | LLMTransientError | 429 或 vendor rate limit |
| `LLM_TIMEOUT` | LLMTransientError | 请求超时 |
| `LLM_SERVER_ERROR` | LLMTransientError | 5xx |
| `LLM_INVALID_KEY` | LLMPermanentError | 401 / 403 |
| `LLM_MODEL_NOT_FOUND` | LLMPermanentError | model 字段无效 |
| `LLM_CONTENT_BLOCKED` | LLMPermanentError | 因内容策略被拒（敏感词等） |
| `OUTPUT_PARSE_ERROR` | OutputParseError | 返回的不是合法 JSON |
| `OUTPUT_VALIDATION_FAILED` | OutputValidationError | 字段 / 类型 / 必填项不符 |
| `SELF_CHECK_FAILED` | SelfCheckError | 自检发现问题 |
| `GATE_FAILED` | GateFailure | gate 给出 pass=false |
| `INPUT_VALIDATION_FAILED` | InputValidationError | 上游输入 schema 不符 |
| `EXTENSION_NOT_FOUND` | ExtensionLoadError | enabledExtensions 中的 id 不存在 |
| `EXTENSION_VERSION_MISMATCH` | ExtensionLoadError | 版本范围不满足 |
| `EXTENSION_CONFLICT` | ExtensionLoadError | conflictsWith 命中 |
| `EXTENSION_CYCLE` | ExtensionLoadError | dependsOn 有环 |
| `SPEC_VERSION_MISMATCH` | ExtensionLoadError | 扩展声明的 specVersion 与当前模板版本不兼容 |
| `INTEGRITY_EVENTS_CORRUPTED` | IntegrityError | events.jsonl 解析失败 / realIndex 不连续 |
| `INTEGRITY_HASH_MISMATCH` | IntegrityError | replay(events) 与 current.json.hash 不一致 |
| `STORAGE_LOCK_FAILED` | StorageError | 无法获取 Project 写锁 |
| `STORAGE_DISK_FULL` | StorageError | 写盘失败 ENOSPC |
| `STORAGE_PERMISSION_DENIED` | StorageError | 权限错误 |
| `ABORTED_BY_USER` | ControlSignal | 用户主动中止 |
| `ESCALATED_TO_HUMAN` | ControlSignal | 自动升级 HITL |
| `DEADLINE_EXCEEDED` | ControlSignal | 超出 budget |

---

## 3. 重试策略

### 3.1 LLMTransientError

- 指数退避：基线 1s，每次 ×2，上限 30s；
- 最多重试 3 次；
- 重试前 jitter ±20%；
- 超过上限抛 `DeadlineExceeded`，但**不**升级为致命错误（外层可能继续）。

### 3.2 OutputParseError / OutputValidationError

- 同一次 Agent 调用内最多重试 1 次；
- 重试时在 prompt 末尾追加：
  - parse error：`你上一次返回的不是合法 JSON。请只输出一个 JSON 对象。`
  - validation error：`你上一次返回违反 schema：<errors>。请修正后重发。`
- 仍失败抛错由 Stage 层捕获。

### 3.3 SelfCheckError

- **不重试本次 Agent 调用**；
- 把 issue 加入 result.issues；
- Gate 层综合判断。

### 3.4 GateFailure

- 由 Stage 层处理；流程：
  1. `retryCount < maxRetries` → 把 hint 加入下次 prompt，重跑 Stage；
  2. 否则升级 HITL。
- `maxRetries` 默认 2，由 `project.runtime.maxStageRetries` 覆盖。

### 3.5 UnrecoverableError

- 不重试；
- 写 trace；
- 把 Project 状态置为 `ABORTED`（或更细的 `ERROR`，由实现决定）；
- 抛给调用方。

### 3.6 EscalateToHuman

- Chapter / Stage 状态切到对应 HITL 状态；
- 编排器调用 `onHumanReview` 回调；
- 在 humanAction 到来前不再推进。

---

## 4. 升级矩阵

| 触发 | 单次行为 | 累计阈值 | 升级 |
|---|---|---|---|
| OutputValidation 失败 | 重试 1 次 | 同阶段 ≥ 3 次 | escalate_to_hitl |
| SelfCheck 失败 | 加 issue | issue 含 critical | gate 自动 fail |
| Gate fail | retry | retryCount ≥ maxStageRetries | escalate_to_hitl |
| Gate fail（相同 ruleId 重复） | retry | 同 ruleId 连续 2 次失败 | escalate_to_hitl |
| LLM 临时失败 | 退避重试 | 累计 retry ≥ 3 | DeadlineExceeded |
| events.jsonl 损坏 | — | 一次即致命 | UnrecoverableError + abort |

---

## 5. 用户可观察的错误返回

`Orchestrator.run()` 的最终结果应统一为：

```jsonc
{
  "status": "done" | "awaiting_human" | "aborted" | "error",
  "currentStage": "...",
  "lastDecision": { /* GateDecision 或 null */ },
  "error": null | { "code": "...", "message": "...", "details": {...} },
  "summary": {
    "chaptersConfirmed": 3,
    "chaptersTotal": 3,
    "tokenUsage": { "input": 12345, "output": 6789 }
  }
}
```

调用方应优先检查 `status`，再读 `error.code` 做分支处理。
