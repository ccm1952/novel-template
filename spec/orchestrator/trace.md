# Trace 协议

Trace 是把编排器内部"看不见的中间状态"记录到磁盘的机制，便于事后审计、回归测试与 debug。

启用与否由 `project.json.trace.enabled` 控制；默认关闭。

---

## 1. 写入位置

```
<projectRoot>/state/trace/
├─ <yyyymmdd>/
│   ├─ <hhmmss>-<seq>-<agentId>.json         # 单次 Agent 调用
│   ├─ <hhmmss>-<seq>-gate-<stageId>.json    # 单次 Gate 决策
│   └─ <hhmmss>-<seq>-extension-load.json    # 一次扩展加载结果
```

`seq` 为当日内的单调自增计数器（4 位补零）。

---

## 2. 一份 Agent trace 的结构

```jsonc
{
  "kind": "agent_call",
  "ts": "2026-06-01T10:23:45.123Z",
  "projectId": "campus-2026",
  "stageId": "drafting",
  "agentId": "scene-writer",
  "chapterId": "ch-ep01",
  "sceneId": "scene-ch-ep01-02",
  "attempt": 1,
  "tier": "medium",
  "model": "<llm-model-name-if-available>",
  "prompt": {
    "system": "<已经做过 redaction 的 system prompt>",
    "user": null,
    "variablesUsed": ["beat","worldSnapshot","styleProfile","intents"]
  },
  "inputsHash": "sha256:...",
  "outputRaw": "<LLM 原始返回字符串>",
  "outputParsed": { /* 通过 schema 校验后的对象 */ },
  "validation": {
    "ok": true,
    "errors": []
  },
  "selfCheck": {
    "passed": ["字数偏差 ≤ 30%", "视角统一"],
    "failed": []
  },
  "issues": [],
  "metadata": {
    "tokenUsage": { "input": 1234, "output": 567 },
    "latencyMs": 4321
  }
}
```

---

## 3. Gate trace

```jsonc
{
  "kind": "gate_decision",
  "ts": "...",
  "stageId": "ai-validation",
  "chapterId": "ch-ep01",
  "decision": { /* GateDecision JSON */ },
  "rubricId": "scene-draft",
  "inputIssues": [ /* 各 validator 输出 */ ],
  "previousDecisions": [ /* 最近 3 条 */ ]
}
```

---

## 4. Extension load trace

```jsonc
{
  "kind": "extension_load",
  "ts": "...",
  "templateRoot": "...",
  "projectRoot": "...",
  "enabled": [ { "id": "ext.character.base", "version": "0.1.0", "scope": "global" } ],
  "topoOrder": ["ext.character.base", "ext.character.background.standard", ...],
  "conflicts": [],
  "warnings": []
}
```

---

## 5. Redaction（敏感信息脱敏）

trace 默认会包含 prompt 全文与 LLM 返回，**可能泄露用户隐私 / Token / Bible 内容**。编排器**必须**：

1. 不写入 LLM API Key、不写入 Bearer Token；
2. 对 `project.json.trace.redaction.rules` 中匹配的字段做替换：
   - 默认 redaction：邮箱、手机号、身份证号、IPv4 地址；
   - 用户可在 project.json 中追加正则；
3. 对 `project.json.trace.redaction.excludePaths` 中标注的路径直接置 `"<redacted>"`；
4. 在 trace 文件顶部写一个布尔 `"redacted": true/false`，让审计端可知。

---

## 6. 大小控制

- 单个 trace 文件**不**应超过 5 MB；超出时 `outputRaw` 字段做截断（保留首尾各 1 MB），并标 `"truncated": true`。
- `state/trace/` 目录可由 `project.json.trace.maxDays` 控制清理；编排器**不**自动删除（只允许独立的清理工具）。

---

## 7. 回放工具（推荐）

SDK 应提供一个 `replayTrace(projectRoot, ts)` 工具：

- 读取指定时间点 / agent 的 trace；
- 用相同 prompt + 相同 inputs 再次调用 LLM；
- 比较新旧 output 的差异；
- 不写盘（pure dry run）。

用途：

- 回归测试（确认升级后 LLM 输出仍能通过 schema 校验）；
- A/B 比对（切换 tier 后输出有何不同）。

---

## 8. 与 events.jsonl 的区别

| | trace | events.jsonl |
|---|---|---|
| 真相源 | 否 | 是 |
| 影响重放 | 否 | 是 |
| 默认启用 | 否 | 是 |
| 可删除 | 可（清理） | 不可（删除会破坏 I-O2） |
| 隐私敏感 | 高 | 中 |

绝**不**能把 trace 当作"事件源"使用。
