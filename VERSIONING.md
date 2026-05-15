# 版本策略

本仓库的**规范本体**与每一个**扩展模块**都独立使用 [语义化版本](https://semver.org/lang/zh-CN/)（SemVer），格式为 `MAJOR.MINOR.PATCH`。

## 语义

| 位 | 何时递增 | 例子 |
|---|---|---|
| **MAJOR**（主版本号） | 出现**破坏性变更**，即任何不向后兼容的修改 | 删除一个 schema 字段、变更字段类型、变更阶段流水线的顺序、重命名 Agent ID、修改硬规则集合 |
| **MINOR**（次版本号） | 新增向后兼容的功能 | 新增可选字段、新增 Agent / Skill / Rule、新增阶段步骤、新增风格档案 |
| **PATCH**（补丁号） | 不影响行为的修复或文字调整 | 修复错别字、补充示例、澄清描述、修正 schema 中的 description 文案 |

预发布版本可以追加后缀，例：`0.2.0-rc.1`、`0.3.0-alpha.2`。

---

## 三类对象各自的版本

| 对象 | 版本承载位置 | 含义 |
|---|---|---|
| 规范本体 spec | `spec/overview.md` 顶部 `specVersion`，以及发布 tag | 整个 `spec/` 目录及其 schema 的兼容性 |
| 扩展模块 | 每个扩展的 `manifest.json` 中 `version` 字段 | 该扩展自身的版本 |
| Project（具体小说实例） | `project.json` 中 `specVersion` | 该小说所依赖的规范版本（运行时会用此字段做兼容性校验） |

### 扩展声明与 spec 的兼容关系

扩展在自己的 manifest 中声明对规范本体的兼容区间：

```json
{
  "id": "ext.character.background.standard",
  "version": "0.1.0",
  "specVersion": ">=0.1.0 <1.0.0"
}
```

Project 启动时，运行时按此字段做版本相容性检查。

---

## 兼容性承诺

- **0.x.y**：稳定承诺较弱；MINOR 升级也可能带来不向后兼容的小调整，但每次必须在 `CHANGELOG.md` 中明示。
- **>=1.0.0**：严格遵守 SemVer；任何破坏性变更必须经历 MINOR 阶段的**废弃期**（至少一个 MINOR 版本），并在 `CHANGELOG.md` 标记。

---

## 发版流程（仅在使用 git tag 时适用）

1. 完成开发并通过 B 阶段自检；
2. 在 `CHANGELOG.md` 中将 `[未发布]` 段落改写为新版本号 + 发布日期；
3. 提交并打 tag：`v0.X.Y`；
4. 若有破坏性变更，必须在 README 顶部更新迁移指南或链接到对应的迁移说明文档。

---

## 与 Project 兼容性的关系

一部小说的 `project.json` 中 `specVersion` 一旦确定，运行时会以该版本对应的规范契约来解释所有数据。规范本体升级后，若新版与小说所用版本不兼容，则需要：

1. 创建该小说的"迁移分支"；
2. 应用版本之间的迁移脚本（位于该规范版本对应的 `migrations/` 目录，B2 阶段引入）；
3. 通过迁移后再切换 `project.json.specVersion`。

详见 `spec/persistence.md` 中的"版本迁移"章节。
