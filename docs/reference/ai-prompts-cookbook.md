# AI Prompt Cookbook

> 让 AI 干活的现成 prompt 模板。直接复制 → 替换占位符 → 粘贴。

按"我想做什么"分组。所有 prompt 都假设 AI 已加载本模板仓库为上下文。

---

## 1. 初始化

### 1.1 创建新项目（脚本不可用时）

```text
请按 spec/project-layout.md 在 my-novels/{{PROJECT_ID}}/ 下创建最小骨架：
- 创建目录：bible/characters / bible/.history / chapters / beats / drafts / manuscript / state / state/snapshots / qa / delivery / extensions
- 生成 project.json，参照 spec/schemas/Project.schema.json，关键字段：
  id={{PROJECT_ID}}, title="{{TITLE}}", language=zh-CN, genre={{GENRE}}, targetWords={{N}}, specVersion=0.1.0, templateRoot="../.."
  enabledExtensions=[ext.character.base@^0.1.0, ext.character.background.standard@^0.1.0, ext.character.personality.bigfive@^0.1.0, ext.character.appearance@^0.1.0, ext.character.speech-habits@^0.1.0, ext.character.arc.three-stage@^0.1.0, ext.style.{{STYLE}}@^0.1.0]
  hitl: { enabled: true, granularity: chapter }
- 生成最简 README.md
完成后用 Project.schema.json 自检。
```

### 1.2 立项（Intake）

```text
请按 spec/agents/intake.md 担任 IntakeAgent，跟我聊故事种子。我的初步想法：
{{IDEA}}

请先问 3-5 个关键问题（题材 / 篇幅 / 主题 / 主要角色 / 期望基调）。
我回答后，写 bible/story-brief.json，参照 spec/schemas/StoryBrief.schema.json。
完成后用 schema 自检。
```

---

## 2. 准备 Bible

### 2.1 世界观

```text
请按 spec/agents/world-builder.md 担任 WorldBuilder。
读 bible/story-brief.json。
写 bible/world.json：
- 至少 3 个 places，每个有 atmosphere
- timeFrame 完整
- 必填 tabu：{{TABU_LIST}}
- 给 3-5 个 motifs
完成后用 WorldSetting.schema.json 自检。
```

### 2.2 一次性生成 N 个角色

```text
请按 spec/agents/character-designer.md 担任 CharacterDesigner。
基于 bible/world.json 与 bible/story-brief.json，生成 {{N}} 个角色：
1. ch-001: {{NAME_1}} - {{ROLE_1}}（roleInStory={{ROLE_TAG_1}}）
2. ch-002: {{NAME_2}} - {{ROLE_2}}
...

每个角色必须包含：
- core 全字段（roleInStory / gender / age / occupation / shortDescription / values / goals[] / wealthLevel / socialStatus / emotionalState）
- modules.background / personality.bigfive / appearance / speech / arc

角色之间在 goal.type 上必须有差异（至少 2 种不同的 type）。
完成后用 Character.schema.json 逐个自检。
```

### 2.3 关系矩阵

```text
请基于 bible/characters/ 现有所有角色，生成 bible/relationships.json：
- 每对角色生成 2 条记录（A→B 和 B→A）
- label 与 metrics 必须一致（friend 时 trust > 0；enemy 时 affection < 0 等）
- 初始关系应该合理：初次见面 ≈ stranger / acquaintance
完成后用 Relationship.schema.json 自检。
```

### 2.4 从结局倒推大纲

```text
我已经想好结局：{{ENDING_TEXT}}

请按 spec/agents/plot-architect.md 担任 PlotArchitect，从结局倒推：
- structure: {{three_act|five_act|kishotenketsu|...}}
- 反推 climax → midpoint → first_turn → inciting → hook
- 每个节点给 expectedStoryTime / participants / tensionLevel
- 标 isKeyNode=true 给关键节点
- ending.tone={{TONE}}, characterEndStates 给每个主要角色一句话
完成后用 StoryOutline.schema.json 自检。
```

### 2.5 风格

```text
请按 spec/agents/style-curator.md 担任 StyleCurator。
基于已有 bible 与 ext.style.{{STYLE}}，写 bible/style.json：
- extensionRef: ext.style.{{STYLE}}
- pov={{POV}}, tense={{TENSE}}
- narrativeVoice.tone: {{TONE_LIST}}, lyricism={{0-1}}
- lexical.preferredWords: {{WORDS}}
- lexical.avoidWords: {{AVOID}}
- syntax.sentenceLength.preferredAvg={{N}}
- userPreferences.extraNotes: "{{NOTE}}"
完成后用 StyleProfile.schema.json 自检。
```

### 2.6 让 AI 整体过一遍 Bible 给我看

```text
请用 templates/story-bible.tmpl.md 的格式，把当前 bible/ 下的 world / characters / relationships / outline / style 浓缩成一份 Bible Review，输出为 Markdown。
特别标注：
- 任何字段不一致 / 内部矛盾
- 关键节点的因果链
- 角色 goal 的差异化
- 结局可达性（characterEndStates 是否能由 outline 实现）
```

---

## 3. 章节循环

### 3.1 章节拆分

```text
请按 spec/agents/chapter-splitter.md 担任 ChapterSplitter。
读 bible/outline.json / characters / world。
写 chapters/chapters.json：
- 篇幅 {{short|novella|novel}}，建议 {{N}} 章
- 覆盖所有 isKeyNode=true 的节点
- 章间 storyTime 单调不重叠
- tensionLevel 给一个合理曲线，不允许连续 3 章 = 1
- 每章 estimatedWords / pov / participantIds
完成后用 Chapter.schema.json 自检。
```

### 3.2 Beat 规划

```text
请按 spec/agents/beat-planner.md 为 ch-ep{{NN}} 写 beats/ch-ep{{NN}}.json：
- 拆 {{M}} 个 beat，每个 ~{{WORDS}} 字
- 每个 beat 必须有 purpose / storyTime / location / participantIds / pov / outlineNodeIds
- 每个 beat 至少 1 个 conflictHook
- beat 之间 storyTime 单调
完成后用 Beat.schema.json 自检。
```

### 3.3 写一章（包含自检）

```text
请按 spec/agents/scene-writer.md 担任 SceneWriter，写 ch-ep{{NN}}：
1. 读 chapters/chapters.json 找到该章 + beats/ch-ep{{NN}}.json
2. 读 state/current.json 拿到截至该章 storyTime 的 WorldSnapshot
3. 对每个 beat 生成一份 drafts/ch-ep{{NN}}/scene-XX.draft.md（含 frontmatter）
4. 写完后自动转入 Stage 3.5：调用 continuity-checker / style-auditor 自检
5. 生成 drafts/ch-ep{{NN}}/ai-validation.json
6. 如果自检通过 → 创建空的 review-session.json 等我审稿
7. 如果不过 → 自动让 reviser 改最多 {{maxRevisionRounds}} 轮，仍不过则 ESCALATED_TO_HUMAN

最后告诉我章节当前 status，并停下等我。
```

### 3.4 我要讨论某段

```text
我对 ch-ep{{NN}} 的 scene-{{KK}} 第 {{P}} 段不满意。
请按 spec/agents/reviewer-liaison.md 担任 ReviewerLiaison：
1. 在 drafts/ch-ep{{NN}}/review-session.json 追加我的 human 消息（refs 指向 scene-{{KK}}:para-{{P}}）
2. 给出你写成这样的理由（引用具体 Character / Style 字段）
3. 提 2-3 个备选改法
不要直接改正文。等我回复。

我的具体意见：{{OPINION}}
```

### 3.5 我要修订

```text
请在 drafts/ch-ep{{NN}}/revision-briefs/rb-{{NNN}}.json 写一份 RevisionBrief：
- scope: {{paragraph|scene|chapter}}
- targets: [{ type: scene, ref: scene-ep{{NN}}-{{KK}} }]
- directives: [{
    kind: rewrite,
    instruction: "{{ACTION}}",
    preserve: [{{PRESERVE}}]
  }]
- constraints.respectRules: [{{RULES}}]
- constraints.wordCountDelta: ±10%

写完后用 RevisionBrief.schema.json 自检。
然后按 spec/agents/reviser.md 担任 Reviser 执行修订，生成 drafts/ch-ep{{NN}}/revisions/v{{V+1}}/，自动重跑 AI 自检。
```

### 3.6 接受这章

```text
我审完没问题。请：
1. 在 drafts/ch-ep{{NN}}/review-session.json 把 state 改为 CONFIRMED
2. 拼合 drafts/ch-ep{{NN}}/scene-*.draft.md 写入 manuscript/ch-ep{{NN}}.md
3. 在 state/events.jsonl 追加 chapter_confirmed 事件 + 衍生事件
4. 更新 state/current.json 与 state/snapshots/t-{{storyTime}}.json
5. 把 chapters/chapters.json 该章 status 改为 PERSISTED
6. 报告：本章追加的 events 列表 + 对 WorldSnapshot 的关键变化
```

---

## 4. 局部修补

### 4.1 加一条事件（幕后 / 时间跳跃）

```text
请在 state/events.jsonl 追加一条 {{KIND}} 事件：
- storyTime: {{STORY_TIME}}
- summary: {{SUMMARY}}
- participants: [{{CHARS}}]
- location: {{LOC}}
- consequences: [
    { op: {{set|merge|inc|add|remove|relation_update}}, path: "{{PATH}}", value: {{VALUE}} }
  ]
- informationPropagation: { immediatelyKnownBy: [{{...}}], secret: {{bool}} }

执行步骤：
1. 读 events.jsonl 末尾确定下一个 realIndex
2. 生成 UUID v4
3. 追加（不是插入）到 events.jsonl 末尾
4. 重放校验：state/current.json 是否还能从 events 重新算出
```

### 4.2 加一个新角色

```text
故事进行到 ch-ep{{NN}} 时引入新角色 {{NAME}}。请：
1. 在 bible/characters/ch-{{NEW_ID}}.json 写新角色（完整 core + modules）
2. 在 bible/relationships.json 加该角色与现有主要角色的双向关系条目
3. 在 state/events.jsonl 追加 character_introduced 事件，storyTime={{TIME}}
4. 如果该章已经 PERSISTED，需要先 chapter_rollback 才能让新角色"提前"出现；
   否则只允许在 ch-ep{{NN}} 及以后出现
5. 报告操作步骤与潜在风险
```

### 4.3 撤销一整章

```text
请撤销 ch-ep{{NN}}：
1. 在 state/events.jsonl 追加 chapter_rollback 事件，causes 指向该章的 chapter_confirmed event
2. 把 manuscript/ch-ep{{NN}}.md 移到 manuscript/.archive/<timestamp>/
3. 把 chapters/chapters.json 该章 status 改回 PLANNED
4. 重新物化 state/current.json
5. 报告：撤销后哪些后续章节会受影响（如果有 N+1 章引用了被撤章的衍生事实）
```

### 4.4 把角色弧线整体重塑

```text
ch-{{ID}} 的 arc 我不满意。请：
1. 在 bible/.history/<timestamp>/ch-{{ID}}.json 备份现有
2. 重新设计 modules.arc：
   - fromState: {{FROM}}
   - toState: {{TO}}
   - turningPoints: 至少 {{N}} 个，每个有 storyTime / drivenBy / expectedEffect
3. 追加 bible_revision 事件
4. 扫现有 manuscript/，报告哪些已落盘场景与新 arc 冲突（不要改正文）
```

---

## 5. 终审 / 交付

### 5.1 跑终审

```text
所有章节已 PERSISTED。请进入 Stage 5（qa）：
1. 全文跑 continuity-checker：检查 R-* 全部硬规则
2. 全文跑 style-auditor：检查 S-* 全部软规则
3. 全文跑 pace-check
4. （如果是长篇）跑 longform-continuity-auditor mode=final
5. 生成 qa/continuity.json / qa/style.json / qa/pacing.json / qa/final-report.md
6. Director rubric 评分 ≥ {{qaScoreThreshold}}
报告通过情况；不通过列出 critical issue。
```

### 5.2 交付

```text
qa 已通过。请进入 Stage 6（delivery）：
1. 把 manuscript/ch-ep*.md 按章节顺序拼成 delivery/story.md
2. 从 bible/characters 与 state/current.json 生成 delivery/character-sheet.md
3. 从 state/events.jsonl 按 storyTime 生成 delivery/timeline.md
4. 从 state/current.json relationships 生成 delivery/relationship-graph.md
5. 报告 delivery/ 下文件清单与总字数
```

---

## 6. 通用自检 / 修复

### 6.1 全 schema 自检

```text
请把 my-novels/{{PROJECT_ID}}/ 下所有 *.json 对照 spec/schemas/ 自检：
- project.json → Project.schema.json
- bible/world.json → WorldSetting.schema.json
- bible/characters/*.json → Character.schema.json
- bible/relationships.json → Relationship.schema.json
- bible/outline.json → StoryOutline.schema.json
- bible/style.json → StyleProfile.schema.json
- chapters/chapters.json → Chapter.schema.json
- beats/*.json → Beat.schema.json
- state/events.jsonl → Event.schema.json（逐行）
- state/current.json → WorldSnapshot.schema.json

报告所有不通过的字段，不要直接改。
```

### 6.2 事件回放校验

```text
请基于 spec/orchestrator/event-replay.md：
1. 从空 WorldSnapshot 开始
2. 按 realIndex 顺序回放 state/events.jsonl 全部事件
3. 计算最终 WorldSnapshot 的 hash（按 spec/orchestrator/event-replay.md 的 hash_snapshot 算法）
4. 对比 state/current.json 现存内容的 hash
若不一致，定位到第一个产生差异的事件 ID。
```

### 6.3 跨文件一致性扫描

```text
请扫一遍 my-novels/{{PROJECT_ID}}/：
1. bible/outline.json 中所有 isKeyNode=true 的节点，是否被 chapters/chapters.json 的 outlineNodeIds 全部覆盖
2. chapters/chapters.json 中每章 beatIds 是否对应 beats/<chapterId>.json 存在
3. beats/*.json 中每个 sceneId 是否对应 drafts/<chapterId>/scene-XX.draft.md 存在
4. state/events.jsonl 中所有 sourceRefs.chapterId / sceneId 是否合法
5. relationships.json 中每对角色是否双向各一条
报告所有问题。
```

---

## 7. 配置 / 调整

### 7.1 临时降级某规则

```text
请把 S-{{RULE}} 临时禁用：
1. project.json.rules.disable 加入 "S-{{RULE}}"
2. 报告该规则原本检测的内容，方便我后悔时知道关掉的是什么
（硬规则 R-* 不能 disable）
```

### 7.2 改 HITL 粒度

```text
本章很长（>{{N}} 字），临时把 hitl.granularity 改为 scene。
完成该章后请提醒我改回 chapter。
```

### 7.3 调阈值放宽 AI 自检

```text
我想让 AI 自检过线分从 {{OLD}} 改为 {{NEW}}（更宽松）。
请改 project.json.runtime.aiValidationScoreThreshold，并提醒我：
本次改动可能让什么级别的问题漏过。
```

---

## 8. 调试

### 8.1 让 AI 解释某次决策

```text
你刚写的 ch-ep{{NN}}/scene-{{KK}} 第 {{P}} 段，
为什么选用 "{{PHRASE}}" 这种表达？
请引用具体的 Character.modules.speech / StyleProfile / WorldSetting 字段，逐项说明依据。
```

### 8.2 为什么某规则被触发

```text
ai-validation.json 报告 issue: {{ISSUE_ID}}, rule: {{RULE_ID}}。
请：
1. 用一句话翻译规则 {{RULE_ID}} 的意图
2. 指出本次违反在哪几行 / 哪几个字段
3. 给出 2 种最小修订方案
```

### 8.3 帮我找上下文

```text
我想知道 "{{KEYWORD}}" 在本项目里都出现在哪些地方。
请扫 bible/ / chapters/ / beats/ / drafts/ / manuscript/ / state/，按文件分组列出。
```

---

## 心法

1. **占位符替换前再读一遍**：尤其是 ID 部分，错一个字符 schema 就挂。
2. **每个 prompt 末尾都让 AI 自检**：模板 schema 是免费的护城河。
3. **不确定时让 AI 解释，不让 AI 改**：先理解再行动。
4. **改完 Bible 一定补 `bible_revision` 事件**：否则 events ⇆ Bible 失同步。
