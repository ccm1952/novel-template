# 单部小说的目录结构

本文定义一部小说（Project）所必须遵循的目录结构。所有调用方实现都应按此结构读写文件。

---

## 一、最小骨架

```
<projectRoot>/                              一部小说的根目录
├─ project.json                             身份证 + 配置
├─ README.md                                作者撰写的小说简介（推荐）
│
├─ bible/                                   故事圣经（Stage 1 产物）
│   ├─ world.json                           WorldSetting
│   ├─ characters/
│   │   ├─ <characterId>.json               每个角色一个文件
│   │   └─ ...
│   ├─ relationships.json                   关系矩阵
│   ├─ outline.json                         StoryOutline
│   ├─ style.json                           StyleProfile
│   └─ .history/                            修订历史（每次 bible 变更前备份）
│       └─ <timestamp>/
│           └─ <filename>
│
├─ chapters/                                Stage 1.5 产物
│   └─ chapters.json                        Chapter[]
│
├─ beats/                                   Stage 2 产物
│   ├─ <chapterId>.json                     该章节的 Beat[]
│   └─ ...
│
├─ drafts/                                  Stage 3-4 工作区（未确认稿）
│   ├─ <chapterId>/
│   │   ├─ scene-01.draft.md                场景草稿（带 frontmatter）
│   │   ├─ scene-02.draft.md
│   │   ├─ ai-validation.json               AI 自检结果
│   │   ├─ review-session.json              HITL 会话日志
│   │   ├─ revision-briefs/
│   │   │   ├─ rb-001.json
│   │   │   └─ ...
│   │   └─ revisions/
│   │       ├─ v1/                          每轮修订的快照
│   │       │   └─ scene-XX.draft.md
│   │       └─ v2/
│   │           └─ scene-XX.draft.md
│   └─ ...
│
├─ manuscript/                              已 CONFIRMED 的权威成稿
│   ├─ <chapterId>.md                       拼合后的章节正文（不可变）
│   ├─ ...
│   └─ .archive/                            被回滚章节的存档
│       └─ <timestamp>/
│           └─ <chapterId>.md
│
├─ state/                                   事件源与物化视图
│   ├─ events.jsonl                         AppendLog：所有事件
│   ├─ current.json                         最新 WorldSnapshot
│   ├─ snapshots/                           关键 storyTime 的快照
│   │   ├─ t-<storyTime>.json
│   │   └─ ...
│   └─ .lock                                运行时进程锁（运行时自动管理）
│
├─ qa/                                      Stage 5 全文校验报告
│   ├─ continuity.json
│   ├─ style.json
│   ├─ pacing.json
│   └─ final-report.md
│
├─ delivery/                                Stage 6 交付资产
│   ├─ story.md                             拼合的完整成稿
│   ├─ character-sheet.md
│   ├─ timeline.md
│   └─ relationship-graph.md
│
├─ extensions/                              （可选）本 Project 私有扩展
│   └─ <local-ext-id>/
│       ├─ manifest.json
│       └─ ...
│
└─ trace/                                   （可选，默认关闭）LLM 调用审计
    └─ <date>/<agent>/<callId>.json
```

---

## 二、文件命名约定

| 类型 | 命名规则 |
|---|---|
| 角色 ID | `ch-<3 位数字>`，如 `ch-001`、`ch-002` |
| 章节 ID | `ch-ep<2 位数字>`，如 `ch-ep01`、`ch-ep02`（与角色 ID 区分） |
| Beat ID | `beat-<chapterId>-<2 位数字>`，如 `beat-ep01-03` |
| Scene 文件 | `scene-<2 位数字>.draft.md`，如 `scene-01.draft.md` |
| 修订快照 | `revisions/v<整数>/scene-XX.draft.md` |
| 事件 ID | UUID v4 |
| 修订建议 ID | `rb-<3 位数字>`，按章节内顺序 |
| 故事时间 | ISO 8601 字符串（如 `2026-03-15T08:30:00`），允许"故事内虚构时间"，但必须可比较 |

> 这些命名约定是**推荐**而非强制，但 examples/short-story-001/ 与 templates/ 都按此约定生成，调用方建议遵循以获得更好的工具链兼容性。

---

## 三、project.json 字段

详见 [`schemas/Project.schema.json`](schemas/Project.schema.json)。关键字段速览：

```jsonc
{
  "id": "campus-2026",
  "title": "（暂定）十八岁的夏天",
  "language": "zh-CN",
  "genre": "校园群像",
  "targetWords": 12000,
  "createdAt": "2026-05-14T10:00:00Z",
  "updatedAt": "2026-05-14T18:00:00Z",
  "specVersion": "0.1.0",
  "templateRoot": "../..",
  "localExtensionsDir": "extensions",
  "enabledExtensions": ["ext.character.base@^0.1", "..."],
  "rules": {
    "disable": [],
    "override": {}
  },
  "hitl": {
    "enabled": true,
    "maxDiscussionRounds": 10,
    "autoAcceptIfNoIssue": false
  },
  "trace": {
    "enabled": false
  },
  "runtime": {
    "maxConcurrentLlmCalls": 4,
    "maxStageRetries": 3,
    "maxRevisionRounds": 3,
    "aiValidationCriticalThreshold": 0,
    "aiValidationScoreThreshold": 0.75,
    "qaScoreThreshold": 0.8,
    "strictExtensions": false
  },
  "llm": {
    "tiers": {
      "small":  { "purpose": ["voicer","continuity-checker","style-auditor"] },
      "medium": { "purpose": ["scene-writer","beat-planner","chapter-splitter"] },
      "large":  { "purpose": ["director","plot-architect"] }
    }
  }
}
```

---

## 四、SceneDraft 的 Markdown 形态

`drafts/<chapterId>/scene-XX.draft.md` 在 Markdown 前置 YAML frontmatter：

```markdown
---
id: scene-ch-ep01-01
chapterId: ch-ep01
beatId: beat-ep01-01
storyTime: 2026-03-15T08:30:00
participants: [ch-001, ch-002]
location: loc-classroom-301
pov: ch-001
draftVersion: v2
status: AI_VALIDATED
generatedAt: 2026-05-14T18:00:00Z
---

# Scene 01

正文……
```

> Frontmatter 字段需通过 `schemas/SceneDraft.schema.json` 校验。

`manuscript/<chapterId>.md` 不携带 frontmatter，是拼合后的纯成稿。

---

## 五、必须存在 vs 按需创建

| 目录 / 文件 | 必须存在 | 何时创建 |
|---|---|---|
| `project.json` | 是 | 项目初始化 |
| `bible/` | 是（Stage 1 后） | Preparation 完成 |
| `chapters/` | 是（Stage 1.5 后） | ChapterSplit 完成 |
| `beats/` | 是（Stage 2 后） | BeatPlanning 完成 |
| `drafts/` | 是（Stage 3 进行中） | 开始草稿后 |
| `manuscript/` | 否 | 第一个章节 CONFIRMED 后 |
| `state/events.jsonl` | 否 | 第一个事件追加时 |
| `state/current.json` | 否 | 第一个事件追加时 |
| `state/snapshots/` | 否 | 显式物化时 |
| `qa/` | 否 | Stage 5 进行时 |
| `delivery/` | 否 | Stage 6 进行时 |
| `extensions/` | 否 | 有私有扩展时 |
| `trace/` | 否 | `trace.enabled=true` 时 |
| `bible/.history/` | 否 | 第一次 bible 修订时 |
| `manuscript/.archive/` | 否 | 第一次回滚时 |
| `state/.lock` | 否 | 运行时启动时 |

---

## 六、最小可初始化的命令

调用方可参考以下 shell 序列做最小初始化：

```bash
mkdir -p bible/characters bible/.history \
         chapters beats drafts manuscript \
         state state/snapshots qa delivery extensions
```

加上一份合规的 `project.json`、`README.md`（可选）即可。`state/events.jsonl` 可以在第一个事件追加时再创建。

---

## 七、跨目录引用规则

- `bible/characters/<id>.json` 中通过 ID 引用其他对象，**不允许**直接相对路径引用其他文件。
- `chapters/chapters.json` 通过 outlineNodeIds 引用 `bible/outline.json` 内的节点 ID。
- 所有引用都基于"Project 内 ID 全局唯一"的假定。
- 跨 Project 引用一律禁止（详见 [`isolation.md`](isolation.md)）。
