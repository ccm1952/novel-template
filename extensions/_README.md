# Extensions 集合

本目录存放 `novel-template` 的**全局内置扩展**（`scope: global`）。每个扩展是一个独立目录，含：

```
<extension-id>/
├─ EXTENSION.md       人类可读说明 + YAML frontmatter
├─ manifest.json      机器可读注册信息（遵循 spec/extension-manifest.schema.json）
├─ schema-ext.json    （可选）对基础 schema 的扩展
├─ prompts/           （可选）prompt 片段
├─ rules/             （可选）规则
├─ skills/            （可选）所附带的 Skill
└─ data/              （可选）静态数据（如 style snippets）
```

## 内置扩展一览

### 角色模块 character-*

| 扩展 ID | 用途 | hook | 子命名空间 |
|---|---|---|---|
| `ext.character.base` | 生成 Character.core 必填字段 | seed | — |
| `ext.character.background.standard` | 填 modules.background | background | — |
| `ext.character.personality.bigfive` | 填 modules.personality.bigfive | personality | bigfive |
| `ext.character.personality.mbti` | 填 modules.personality.mbti | personality | mbti |
| `ext.character.appearance` | 填 modules.appearance | appearance | — |
| `ext.character.speech-habits` | 填 modules.speech | speech | — |
| `ext.character.arc.three-stage` | 填 modules.arc（起 / 转 / 终） | arc | — |
| `ext.character.trajectory.branches` | 填 modules.trajectory（多分支） | trajectory | — |

### 风格档案 style-*

| 扩展 ID | 风格定位 |
|---|---|
| `ext.style.campus-fresh` | 校园清新：温暖、青涩、克制的抒情 |
| `ext.style.cold-restrained` | 冷峻克制：极简、距离、留白 |
| `ext.style.witty-colloquial` | 诙谐口语：俏皮、节奏快、自嘲 |

## 启用方式

在每部小说的 `project.json.enabledExtensions` 中按 `<id>@<semver-range>` 形式启用：

```json
{
  "enabledExtensions": [
    "ext.character.base@^0.1",
    "ext.character.background.standard@^0.1",
    "ext.character.personality.bigfive@^0.1",
    "ext.character.personality.mbti@^0.1",
    "ext.character.appearance@^0.1",
    "ext.character.speech-habits@^0.1",
    "ext.character.arc.three-stage@^0.1",
    "ext.character.trajectory.branches@^0.1",
    "ext.style.campus-fresh@^0.1"
  ]
}
```

## 编写自定义扩展

按上面的目录结构创建新扩展即可；放在本目录下 → 自动成为全局可见；放在某 Project 的 `extensions/` 下 → 仅该 Project 可见。详见 `spec/extensions.md`。
