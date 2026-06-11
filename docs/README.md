# 文档总览

| 你是谁 | 从这里开始 |
|---|---|
| 第一次接触本模板的作者 | [`getting-started.md`](getting-started.md) |
| 要在已有项目里改某样东西 | [`authoring/`](authoring/) |
| 想拿到常用 AI prompt 模板 | [`reference/ai-prompts-cookbook.md`](reference/ai-prompts-cookbook.md) |
| 实现编排器 / SDK 的开发者 | [`../spec/overview.md`](../spec/overview.md) + [`../spec/orchestrator/`](../spec/orchestrator/) |
| 维护 `novel-cli` / 查 runtime 接力与实测 | [`PHASE4-HANDOFF.md`](PHASE4-HANDOFF.md) + [`../runtime/README.md`](../runtime/README.md) |
| 想自己写扩展 | [`authoring/extensions.md`](authoring/extensions.md) + [`../spec/extensions.md`](../spec/extensions.md) |

---

## 目录

### 入门
- [`getting-started.md`](getting-started.md) · 5-10 分钟极速上手

### 维护 / 接力（runtime）
- [`PHASE4-HANDOFF.md`](PHASE4-HANDOFF.md) · Phase 1–4 A 路径交接、实测数据与后续方向（**A 路径已收尾**）

### 编辑指南 `authoring/`
按对象拆分，每篇约 1-2 屏，按需查阅：

- [`project-setup.md`](authoring/project-setup.md) · 初始化 + `project.json` 字段
- [`world.md`](authoring/world.md) · 世界观（地点 / 禁忌 / 旅行图）
- [`characters.md`](authoring/characters.md) · 角色（核心 + 模块）
- [`relationships.md`](authoring/relationships.md) · 关系矩阵
- [`outline-and-subplots.md`](authoring/outline-and-subplots.md) · 大纲 + 副线
- [`chapters-and-beats.md`](authoring/chapters-and-beats.md) · 章节 / Beats / 场景
- [`events.md`](authoring/events.md) · 事件源（24 种 kind）
- [`style.md`](authoring/style.md) · 风格画像
- [`hitl.md`](authoring/hitl.md) · 章节级人工审稿
- [`extensions.md`](authoring/extensions.md) · 启用 / 禁用 / 自写扩展

### 速查 `reference/`
- [`ai-prompts-cookbook.md`](reference/ai-prompts-cookbook.md) · 让 AI 干活的 prompt 模板集
- [`rules-catalog.md`](reference/rules-catalog.md) · 全规则索引
- [`faq.md`](reference/faq.md) · 常见问题

---

## 文档约定

每篇 `authoring/*.md` 都遵循三段式：

1. **这是什么文件 / 放在哪里**（路径 + schema 引用）
2. **用 AI 操作**（推荐主路径：prompt 模板 + AI 应输出到哪里）
3. **手动编辑**（兜底路径：最小字段 + 常见坑）

碰到任何「字段不知道写什么」的情况，先翻 `examples/short-story-001/` 对应位置的实例。
