# 规则集合

`spec/rules/` 下分两个子目录：

- `hard/`：硬规则，ID 以 `R-` 开头，违反必拒，不可被 Project 配置覆盖。
- `soft/`：软规则，ID 以 `S-` 开头，违反扣分，可被 Project 配置 `disable` 或调整 severity。

每条规则一个 YAML 文件。

## 规则 YAML 形态

```yaml
id: R-FACT-01
name: 事实一致性
kind: hard
severity: critical | must | should | nice
category: continuity | character_voice | style | pacing | ...
appliesTo:
  stages: [drafting, ai-validation, qa]
  artifactTypes: [SceneDraft, Event, ...]
condition: |
  自然语言描述的违反条件
detection:
  strategy: deterministic | llm
  via: <Skill ID 或 Agent ID>
message: |
  违反此规则时给用户看的中文提示
suggestion: |
  修复建议
references:
  - <Schema 路径或文档章节>
```

## 默认规则集合

### Hard rules (R-*)

| ID | 名称 | 主要载体 | 检测 Skill |
|---|---|---|---|
| R-FACT-01 | 事实一致性 | SceneDraft / Event | detect_continuity_issues |
| R-TIME-01 | 时间单调 | Event | detect_continuity_issues |
| R-PRESENCE-01 | 角色在场互斥 | SceneDraft | detect_continuity_issues |
| R-REL-01 | 关系跃迁不可跨级 | SceneDraft | detect_continuity_issues |
| R-GOAL-01 | 重大决策必须有 goal 驱动 | SceneDraft | detect_continuity_issues |
| R-AGE-01 | 行为风格匹配年龄阶段 | SceneDraft | detect_continuity_issues |
| R-VOICE-01 | 角色台词与声音一致性 | SceneDraft | voice_consistency_check |
| R-KNOWLEDGE-01 | 角色知识边界（防未来 / 防泄漏） | SceneDraft | check_knowledge_leakage |
| R-CAUSAL-01 | 因果完整性（无凭空跳变） | SceneDraft / Event | check_causal_chain |
| R-TABU-01 | 世界禁忌内容 | SceneDraft | check_world_constraints |
| R-WORLD-RULE-01 | 世界特殊规则 | SceneDraft / Event | check_world_constraints |
| R-IDENTITY-01 | 角色身份不变量 | Event | check_identity_invariants |
| R-NAME-01 | 命名一致性 | SceneDraft | check_naming_consistency |
| R-LONGFORM-CHRONOLOGY-01 | 长篇跨章时间显式化 | Chapter / Event | detect_continuity_issues |
| R-OFFSCREEN-EVENTS-01 | 幕后事件必须显式 | Chapter / Event | detect_offscreen_gaps |
| R-LOCATION-TRAVEL-01 | 旅行时长合理性 | SceneDraft / Event | check_location_travel |
| R-DEATH-PERMANENCE-01 | 角色死亡不可逆 | SceneDraft / Event / Beat | check_identity_invariants |
| R-CONTENT-RATING-01 | 内容尺度上限 | SceneDraft | check_content_safety |
| R-COPY-AVOIDANCE-01 | 防剽窃（参考作品相似度） | SceneDraft | check_copy_similarity |
| R-PII-LEAKAGE-01 | 个人信息与真实事件防泄漏 | SceneDraft / Character / WorldSetting | check_content_safety |

### Soft rules (S-*)

| ID | 名称 | 检测 Skill |
|---|---|---|
| S-STYLE-01 | 句长分布在容差区间 | score_text_style |
| S-DIALOGUE-01 | 对白占比合理 | score_text_style |
| S-PACE-01 | 张力曲线连续 3 项不为 1 | pace_check |
| S-POV-01 | 视角切换有明显分隔 | score_text_style |
| S-LEX-01 | 词汇偏好与禁用 | score_text_style |
| S-SENSORY-01 | 感官多样性 | detect_sensory_balance |
| S-METAPHOR-01 | 比喻 / 修辞密度区间 | score_text_style |
| S-CLICHE-01 | 陈词滥调与网络流行语 | detect_cliche |
| S-SHOW-NOT-TELL-01 | 动作呈现 vs 直接告诉 | detect_show_not_tell |
| S-CHEKHOV-01 | 契诃夫之枪（伏笔回收） | track_foreshadow |
| S-PARA-LEN-01 | 段落长度分布在容差区间 | score_text_style |
| S-NARRATIVE-MODE-01 | 叙述模式与人称一致性 | score_text_style |
| S-EMOTION-CALIBRATION-01 | 情绪强度与表现强度匹配 | check_emotion_calibration |
| S-DESCRIPTION-DENSITY-01 | 描写密度（防长描写堵塞） | score_text_style |
| S-OPENING-VARIETY-01 | 场景 / 章节开篇多样性 | detect_opening_variety |
| S-PUNCT-01 | 标点风格匹配 | score_text_style |
| S-RELATIONSHIP-DECAY-01 | 长期无互动关系自然衰减（长篇） | compute_relationship_decay |
| S-SUBPLOT-INTERLEAVING-01 | 副线交织节奏（长篇） | check_subplot_interleaving |
| S-CHAPTER-ARC-PROGRESS-01 | 主要角色弧推进节奏（长篇） | compute_arc_progress |
| S-WORLDBUILDING-DRIP-01 | 世界观点滴投放（长篇） | detect_worldbuilding_drip |
| S-CHAPTER-LENGTH-BALANCE-01 | 章节字数均衡（长篇） | longform-continuity-auditor 内置 |
| S-FORESHADOW-CADENCE-01 | 伏笔开 / 闭节奏均衡（长篇） | track_foreshadow |
