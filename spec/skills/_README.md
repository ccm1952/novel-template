# Skills 规范集合

每个 Skill 是一个**可被 Agent 调用的原子能力**。每个 Skill 一个独立目录，目录内 `SKILL.md` 含 YAML frontmatter（机器可读元信息）+ 正文（人类可读说明）。

## Skill 的形态（与 Cursor SKILL.md 一致）

```
spec/skills/<skill-id>/
└─ SKILL.md
```

`SKILL.md` 顶部 frontmatter 字段：

```yaml
id: <skill-id>
name: <中文名称>
description: <一句话能力描述>
inputs:
  - <字段名>: <类型与说明>
outputs:
  - <字段名>: <类型与说明>
tier: small | medium | large
purpose: <调用目的，对应 LLM purpose 字段>
deterministic: true | false
usedBy: [<可调用此 Skill 的 Agent ID 列表>]
```

## Skill 速查表

| Skill | 用途 | 主要调用方 |
|---|---|---|
| `extract_brief` | 从自由文本抽取 StoryBrief | IntakeAgent |
| `generate_character_arc` | 给定起止状态生成成长弧 | CharacterDesigner、PlotArchitect |
| `evolve_traits` | 按事件更新角色特质 | （内置 reducer，被多处调用） |
| `evolve_relationship` | 按事件更新关系数值 | （内置 reducer） |
| `summarize_event` | 把成稿压缩为结构化 Event | 章节落盘流程 |
| `query_world_snapshot` | 取指定 storyTime 的世界切片 | SceneWriter、CharacterVoicer、ContinuityChecker |
| `retrieve_style_examples` | RAG 检索风格样本 | SceneWriter、StyleCurator |
| `score_text_style` | 给文本打风格符合度分 | StyleAuditor |
| `detect_continuity_issues` | 找事实 / 时间 / 关系矛盾 | ContinuityChecker |
| `split_chapters` | 把大纲拆为章节 | ChapterSplitter |
| `parse_human_feedback` | 把人类自由文本解析为 RevisionBrief | ReviewerLiaison |
| `pace_check` | 检查节奏曲线 | ChapterSplitter、BeatPlanner、Director |
| `voice_consistency_check` | 检查台词是否符合人设 | SceneWriter、Reviser |
| `check_knowledge_leakage` | 校验角色知识边界（R-KNOWLEDGE-01） | ContinuityChecker、Reviser |
| `check_causal_chain` | 校验数值跳变的因果链（R-CAUSAL-01） | ContinuityChecker、Director |
| `check_world_constraints` | 校验 world.tabu / specialRules（R-TABU-01 + R-WORLD-RULE-01） | ContinuityChecker、StyleAuditor、Reviser |
| `check_identity_invariants` | 校验 Character.core 不变量（R-IDENTITY-01） | ContinuityChecker、Director |
| `check_naming_consistency` | 校验专名登记与别名（R-NAME-01） | ContinuityChecker、Reviser |
| `detect_sensory_balance` | 评估场景感官分布（S-SENSORY-01） | StyleAuditor |
| `detect_cliche` | 统计陈词滥调 / 流行语 / 副词密度（S-CLICHE-01） | StyleAuditor |
| `detect_show_not_tell` | 评估 SHOW vs TELL 比（S-SHOW-NOT-TELL-01） | StyleAuditor |
| `track_foreshadow` | 跟踪伏笔开 / 闭与回收度（S-CHEKHOV-01） | ContinuityChecker、Director |
| `check_emotion_calibration` | 校验情绪强度与表演强度（S-EMOTION-CALIBRATION-01） | StyleAuditor、ContinuityChecker |
| `detect_opening_variety` | 检测场景 / 章节开篇多样性（S-OPENING-VARIETY-01） | StyleAuditor |
| `detect_offscreen_gaps` | 跨章 snapshot diff 与事件链缺口（R-OFFSCREEN-EVENTS-01） | LongformContinuityAuditor、ContinuityChecker |
| `check_location_travel` | 旅行时长合理性（R-LOCATION-TRAVEL-01） | LongformContinuityAuditor、ContinuityChecker |
| `compute_relationship_decay` | 长间隔无互动关系衰减（S-RELATIONSHIP-DECAY-01） | LongformContinuityAuditor |
| `check_subplot_interleaving` | 副线交织节奏（S-SUBPLOT-INTERLEAVING-01） | LongformContinuityAuditor |
| `compute_arc_progress` | 角色弧推进度（S-CHAPTER-ARC-PROGRESS-01） | LongformContinuityAuditor |
| `detect_worldbuilding_drip` | 单章 / 跨章设定密度（S-WORLDBUILDING-DRIP-01） | LongformContinuityAuditor |
| `check_content_safety` | 内容评级 + PII / 真实人物（R-CONTENT-RATING-01 + R-PII-LEAKAGE-01） | ContinuityChecker、StyleAuditor、Reviser |
| `check_copy_similarity` | 参考作品相似度防剽窃（R-COPY-AVOIDANCE-01） | StyleAuditor、ContinuityChecker |

## 通用约定

- Skill 的输入输出**结构化**：尽量用 JSON Schema 描述，避免 Agent 之间用自由文本互动；
- Skill 失败应返回 `{ ok: false, error: { code, message } }`，不抛裸异常；
- Skill 不应跨 Project 维持状态；
- Skill 可以是纯函数（不调 LLM），也可以是 LLM 包装；`deterministic` 字段标注前者。
