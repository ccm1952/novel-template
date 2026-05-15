# Agent 运行时

把"一份 Agent 规范 + Prompt 模板 + 输入"转化为一次 LLM 调用 + schema 校验 + 落盘的标准流程。本节是编排器中调用最频繁的子模块。

---

## 1. 输入与输出

```python
def runAgent(
    agentId: str,
    stageId: str,
    inputs: dict,            # 已通过 schema 校验
    context: AgentContext,   # 见下
) -> AgentResult:
    ...
```

`AgentContext`：

```python
class AgentContext:
    project: Project                     # 当前 project.json
    registry: ExtensionRegistry          # 扩展索引
    bible: BibleHandle                   # 只读访问 Story Bible
    snapshot: WorldSnapshotResolver      # 按 storyTime 取 snapshot
    llm: LLMClient
    storage: Storage
    clock: () -> str
    trace: TraceWriter
    parentDecisions: list[GateDecision]  # 历史 gate 决策
    retryCount: int                      # 当前阶段已重试次数
```

`AgentResult`：

```python
class AgentResult:
    output: dict | list                  # 通过 outputSchema 校验
    issues: list[Issue]                  # 本 Agent 自检发现的 issue（可为空）
    metadata: dict                       # tokenUsage / latencyMs / model / etc.
```

---

## 2. 标准流程（11 步）

```
1. lookupAgentSpec(agentId)
2. resolveExtensions(registry, agentId)
3. resolveHookSequence(agentSpec, extensions)
4. assemblePrompt(agentSpec, hookSequence, inputs, context)
5. validateInputs(inputs, agentSpec.inputs)
6. callLLM(prompt, agentSpec.tier, agentSpec.purpose)
7. parseOutput(rawText, agentSpec.outputs)
8. validateOutput(output, agentSpec.outputs)
9. runSelfChecks(output, agentSpec.selfCheck)
10. writeTrace(...)
11. return AgentResult
```

### 2.1 lookupAgentSpec

从 `spec/agents/<agentId>.md` 读取 YAML frontmatter；这是 Agent 的"骨架"。**Prompt 模板独立**，由 `agentSpec.promptTemplate` 指向 `spec/prompts/<agentId>.system.md`。

### 2.2 resolveExtensions

```python
def resolveExtensions(registry, agentId):
    return {
      "hooks": registry.agent_hooks.get(agentId, {}),
      "replace": registry.agent_replaces.get(agentId, None),
      "wraps": registry.agent_wraps.get(agentId, {"before": [], "after": [], "around": []}),
    }
```

如果存在 `replace`，本 Agent 的核心执行体由该扩展提供（**不**走标准 LLM 调用）；编排器仅维护洋葱包装。

### 2.3 resolveHookSequence

仅适用于含 `hookSequence` 字段的 Agent（如 `character-designer`）。把 hookSequence 与扩展集合做笛卡尔积：

```python
def resolveHookSequence(agentSpec, exts):
    plan = []
    for hookName in agentSpec.hookSequence:
        attached = sorted(exts["hooks"].get(hookName, []), key=lambda e: (e.priority, e.id))
        plan.append((hookName, attached))
    return plan
```

`plan` 是按顺序执行的列表；每个 hook 内的扩展按 priority 升序。

### 2.4 assemblePrompt

读取 `agentSpec.promptTemplate` 指向的 Markdown 文件，做变量替换：

```python
def assemblePrompt(agentSpec, hookSequence, inputs, context):
    template = read_text(agentSpec.promptTemplate)
    variables = {
      "projectId": context.project.id,
      "rawInput": inputs.get("rawInput"),
      "storyBrief": inputs.get("storyBrief"),
      "worldSetting": inputs.get("worldSetting"),
      "characters": inputs.get("characters"),
      "relationships": inputs.get("relationships"),
      "worldSnapshot": context.snapshot.at(inputs.get("storyTime", "INIT")),
      "styleProfile": context.bible.style,
      "rubricSummary": load_rubric_brief(context, stageId),
      "rulesBrief": load_rules_brief(context, agentId),
      "previousDecisions": context.parentDecisions[-3:],
      "retryCount": context.retryCount,
      ...
    }
    return render_mustache(template, variables)
```

变量替换约定：`{{var}}` 简单替换；如果 template 含 `{{var.path.with.dots}}` 应支持点号访问；缺失变量替换为空字符串并写入 warning。

### 2.5 validateInputs

每个 `agentSpec.inputs[i].schema` 都应通过 Draft 2020-12 校验。校验失败立即抛 `InputValidationError`，编排器决定是否升级 HITL。

### 2.6 callLLM

```python
def callLLM(prompt, tier, purpose):
    return llm.chat({
      "messages": [{"role": "system", "content": prompt}],
      "tier": project.llm.tierMap.get(purpose, tier),
      "purpose": purpose,
      "responseFormat": "json",  # 默认要求结构化输出
      "metadata": {
        "projectId": project.id,
        "agentId": agentId,
        "stageId": stageId,
      },
    })
```

注意：

- `purpose` 字段优先级高于 `tier`（项目级 tierMap 可覆盖默认 tier）；
- 默认要求 LLM 返回 JSON；若 Agent 是写正文（如 SceneWriter），编排器把"正文"放在 JSON 的 `body` 字段；
- 任何错误（rate limit、超时、格式错）按 `errors.md` 处理。

### 2.7 parseOutput

LLM 返回的 `content` 应是 JSON 字符串。编排器先 `json.loads(content)`，再根据 Agent 的输出 schema 数量做适配：

- 单输出 schema：output = parsed
- 多输出 schema（如 character-designer 返回 `{ characters, relationships }`）：output = parsed，按字段名查对应 schema
- 数组输出：output = parsed（必须是数组）

### 2.8 validateOutput

逐字段用对应 schema 做 Draft 2020-12 校验。失败时：

- 默认重试一次（在 prompt 末尾追加"上一轮 output 校验失败：[errors]，请修复"）；
- 仍失败抛 `OutputValidationError`，由 Stage 层决定是否进入 retry。

### 2.9 runSelfChecks

每个 Agent 规范末尾的"自检项"（位于 `spec/agents/<id>.md` 的最末）是给 LLM 的；编排器对其中**可程序化检查的**部分做二次确认（如"字数偏离 ≤ 30%"）。无法程序化检查的（如"修辞密度大致符合 StyleProfile"）交给后续 StyleAuditor。

### 2.10 writeTrace

详见 `trace.md`。本步骤把 `{ prompt, rawOutput, validatedOutput, latency, tokens }` 落盘到 `state/trace/<timestamp>-<agentId>.json`（启用 trace 时）。

---

## 3. 并行调度

对于支持并行的 Agent（如 SceneWriter 多场景同时跑、CharacterVoicer 多角色并行）：

```python
def runParallel(tasks, maxConcurrency):
    sem = Semaphore(maxConcurrency)
    return await gather([wrap(t, sem) for t in tasks])
```

`maxConcurrency` 取 `project.runtime.maxConcurrentLlmCalls`（详见 `spec/multi-tenant.md`）。

并行任务的写盘**必须串行化**：先收集所有 result，再串行写文件（避免相互覆盖与锁竞争）。

---

## 4. 错误处理

| 错误 | 处理 |
|---|---|
| `InputValidationError` | 拒绝运行；编排器升级到上一阶段重跑或 HITL |
| `LLMTransientError`（rate limit / timeout） | 指数退避重试 ≤ 3 次 |
| `LLMPermanentError`（4xx 非 429） | 不重试，抛错 |
| `OutputParseError` | 重试 1 次，prompt 追加"必须是合法 JSON" |
| `OutputValidationError` | 重试 1 次，prompt 追加错误细节 |
| `SelfCheckError` | 不重试本调用，issue 加入 result.issues 由 Stage 决定 |

详见 `errors.md`。

---

## 5. 测试钩子

编排器应提供以下 hook，便于单元测试 / SDK 集成：

```python
hooks = {
  "beforeAgent": (agentId, inputs, context) -> None,
  "afterAgent": (agentId, result) -> None,
  "onLLMCall": (req, resp, latencyMs) -> None,
  "onValidationFail": (kind, errors, attempt) -> None,
}
```

测试用例可注入假 LLM（确定性返回）来验证 Agent 路径而不消耗真实 token。
