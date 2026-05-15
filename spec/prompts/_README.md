# Prompt 模板集合

每个 Agent 对应一份 `<agent-id>.system.md`，是调用方在调用 LLM 时使用的**系统提示模板**。模板中含 `{{变量}}` 插槽，由编排器在运行时填充。

## 模板共有结构

```
# 角色
你是 <Agent 中文名>。<职责一句话>

# 输入（来自编排器，已通过 schema 校验）
<结构化数据 JSON>

# 上下文
<按需注入：WorldSnapshot / StyleProfile / 相关规则摘要 / 角色档案>

# 规则
[硬规则要点列表]
[软规则要点列表]

# 输出契约
严格输出符合 <schema 路径> 的 JSON。禁止其他文本。

# 自检（在输出前）
- [ ] 字段完整
- [ ] 引用的 id 存在
- [ ] 不违反硬规则
- [ ] <Agent 专属自检项>
```

## 通用变量名

- `{{project}}`：当前 Project 元信息
- `{{styleProfile}}`：当前生效的 StyleProfile
- `{{worldSnapshot}}`：截至 storyTime 的世界快照
- `{{rulesBrief}}`：本阶段适用规则的摘要
- `{{schemaForOutput}}`：输出 JSON Schema

## 调用方注意

- 模板中的 `{{...}}` 仅是约定，调用方可以替换为自己的模板引擎语法；
- 模板必须以**简体中文**作为主要语言；标识符（如字段名、ID）保留英文；
- 编排器在填充变量后，应把最终 prompt 与原始变量一并写入 trace（若启用）。

## 速查表

| Prompt 文件 | 对应 Agent |
|---|---|
| `intake.system.md` | IntakeAgent |
| `world-builder.system.md` | WorldBuilder |
| `character-designer.system.md` | CharacterDesigner（hook 编排骨架） |
| `plot-architect.system.md` | PlotArchitect |
| `style-curator.system.md` | StyleCurator |
| `chapter-splitter.system.md` | ChapterSplitter |
| `beat-planner.system.md` | BeatPlanner |
| `scene-writer.system.md` | SceneWriter |
| `character-voicer.system.md` | CharacterVoicer |
| `continuity-checker.system.md` | ContinuityChecker |
| `style-auditor.system.md` | StyleAuditor |
| `reviser.system.md` | Reviser |
| `reviewer-liaison.system.md` | ReviewerLiaison |
| `director.system.md` | Director |
