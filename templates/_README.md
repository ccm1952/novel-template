# Templates 模板集合

`templates/` 目录提供一组可被复制或参考的**人类可读模板**。它们的作用是：

- 作为新建一部小说时的骨架（如 story-bible.tmpl.md）；
- 作为人类作家在 HITL 审稿时的填空表格（如 revision-brief.tmpl.md）；
- 作为 Agent 输出的"人类可读视图"参考（如 chapter-card.tmpl.md）；
- 不是机器读取的 schema，但与 schema 字段一一对应，便于人类思考。

## 模板列表

| 文件 | 用途 |
|---|---|
| `story-bible.tmpl.md` | 创建一部新小说的故事圣经填空表 |
| `chapter-card.tmpl.md` | 单个章节的可读卡片（与 Chapter schema 对应） |
| `beat-sheet.tmpl.md` | 单章节的 Beat 列表填空表 |
| `revision-brief.tmpl.md` | 人类作家给 AI 的修订建议填空表 |

## 使用建议

- 直接复制模板到 `<projectRoot>/<相关目录>/` 下并填空；
- 模板里的 `{{...}}` 是占位符，由人类替换；
- 不要把这些 `.tmpl.md` 视为最终 artifact——最终 artifact 必须是符合 schema 的 JSON。模板只是"思考辅助"。
