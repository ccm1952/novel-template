# Agents 规范集合

本目录为每个内置 Agent 提供一份规范文档。每份文档遵循统一形态：

1. **YAML frontmatter**：机器可读的元信息（ID、阶段、输入/输出 schema、tier、可用 Skill、必须遵守的 Rule）。
2. **角色描述**：本 Agent 在写作流程中的职责定位。
3. **输入 / 输出**：精确到字段；输出严格符合 `outputSchema` 定义的 JSON Schema。
4. **执行约束**：调用方实现编排时必须遵循的步骤、hook、Reducer 等。
5. **自检项**：产出 JSON 前必须检查的清单。
6. **prompt 模板位置**：指向 `spec/prompts/<agent-id>.system.md`。

Agent 的 prompt 模板与本目录的规范文档**分离**，便于调用方在不修改规范的前提下替换提示词。

## Agent 速查表

| ID | 阶段 | tier 建议 | 关键产出 |
|---|---|---|---|
| `intake` | 0 | medium | StoryBrief |
| `world-builder` | 1 | medium | WorldSetting |
| `character-designer` | 1 | medium（hook 内子任务 small） | Character[] |
| `plot-architect` | 1 | large | StoryOutline |
| `style-curator` | 1 | small | StyleProfile |
| `chapter-splitter` | 1.5 | medium | Chapter[] |
| `beat-planner` | 2 | medium | Beat[] |
| `scene-writer` | 3 | medium | SceneDraft |
| `character-voicer` | 3 | small | 角色意图 |
| `continuity-checker` | 3.5 / 5 | small | Issue[] |
| `style-auditor` | 3.5 / 5 | small | Issue[] + 风格分 |
| `reviser` | 4 | medium | SceneDraft 新版 |
| `reviewer-liaison` | 3.6 | small | RevisionBrief / 讨论消息 |
| `director` | 各阶段 | large | GateDecision |

## 通用约定

- 所有 Agent 仅写入自己声明的字段；不修改其它 Agent 的产物。
- 所有输入输出都经过 schema 校验，校验失败由编排器决定重试或升级到 HITL。
- 调用方在调用 LLM 时**必须**传入正确的 `metadata.agentId` 与 `metadata.stageId`，用于审计与限流。
- Character / Style 等扩展点的具体实现见 `extensions/` 目录。
