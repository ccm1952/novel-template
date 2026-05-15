# Orchestrator 规范集合

本目录定义**编排器（Orchestrator）**的接口契约。编排器是把 B1 / B2 中所有"静态规范"运行起来的中间层：它扫描扩展、装配 Agent、按 Stage 调用、写盘、跑 Gate、对接 HITL。

> 注意：本目录**不**绑定具体语言或框架。所有伪代码以可阅读性为主，调用方可以用 TypeScript / Python / Go 等任意语言实现。

## 文档清单

| 文档 | 内容 |
|---|---|
| `overview.md` | 编排器的职责定位、外部接口、与 SDK 集成方式 |
| `state-machine.md` | Project / Stage / Chapter 状态机汇总（去重 + 完整图谱） |
| `extension-loader.md` | 扩展扫描、依赖排序、enabledExtensions 解析、冲突检测 |
| `agent-runtime.md` | 把 Agent 规范 + Prompt 模板 + 输入 → LLM 调用 → schema 校验 → 落盘的标准流程 |
| `event-replay.md` | events.jsonl 物化与 WorldSnapshot 重建算法 |
| `trace.md` | state/trace/ 写入约定、敏感信息脱敏、回放工具 |
| `errors.md` | 标准错误码、重试策略、降级与升级规则 |

## 核心原则

1. **可被任意语言实现**：契约用 JSON Schema、伪代码、状态机图描述，不引入语言耦合；
2. **幂等**：相同输入 + 相同 events.jsonl + 相同扩展集合，必须能复现完全相同的产物（除 LLM 不确定性之外）；
3. **可观测**：所有关键步骤都写入 trace（若启用），便于事后审计；
4. **可中断 / 可续跑**：任何阶段被中断后，重启编排器必须能从 `state/current.json` + `state/events.jsonl` 恢复；
5. **可被 SDK 嵌入**：编排器既可以作为 CLI 独立运行，也可以作为库被外部 SDK 调用。
