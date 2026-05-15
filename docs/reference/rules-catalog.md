# 规则总索引

> 全部 38 条规则（截至 0.1.x）。**硬规则违反必拒，软规则违反扣分**。

完整定义见 [`spec/rules/`](../../spec/rules/)；每条规则的元数据形态见 [`spec/rules/_README.md`](../../spec/rules/_README.md)。

---

## 一、硬规则（`R-*`，16 条）

| ID | 名称 | 主要载体 | 检测 Skill | 一句话 |
|---|---|---|---|---|
| R-FACT-01 | 事实一致性 | SceneDraft / Event | detect_continuity_issues | 不能写出与 Bible / 历史事件矛盾的事实 |
| R-TIME-01 | 时间单调 | Event | detect_continuity_issues | scene/chapter event 的 storyTime 必须严格单调递增 |
| R-PRESENCE-01 | 角色在场互斥 | SceneDraft | detect_continuity_issues | 角色不能同时在两个地点 |
| R-REL-01 | 关系跃迁不可跨级 | SceneDraft | detect_continuity_issues | 单 scene 内 trust 变化 ≤ ±0.3，affection ≤ ±0.25 |
| R-GOAL-01 | 重大决策必须有 goal 驱动 | SceneDraft | detect_continuity_issues | 关键转折必须能对应到某条 goal 或 turning point |
| R-AGE-01 | 行为风格匹配年龄阶段 | SceneDraft | detect_continuity_issues | 角色行为 / 用词必须符合 age.stage |
| R-VOICE-01 | 角色台词与声音一致性 | SceneDraft | voice_consistency_check | 台词必须符合 `modules.speech` |
| R-KNOWLEDGE-01 | 角色知识边界 | SceneDraft | check_knowledge_leakage | 角色不能"提前知道"未发生的事 |
| R-CAUSAL-01 | 因果完整性 | SceneDraft / Event | check_causal_chain | 不允许凭空跳变；事件必须有 cause 链 |
| R-TABU-01 | 世界禁忌内容 | SceneDraft | check_world_constraints | 不能违反 `world.tabu[]` |
| R-WORLD-RULE-01 | 世界特殊规则 | SceneDraft / Event | check_world_constraints | 不能违反 `world.specialRules[]` |
| R-IDENTITY-01 | 角色身份不变量 | Event | check_identity_invariants | 性别 / 出生地等不可变字段不允许被事件改 |
| R-NAME-01 | 命名一致性 | SceneDraft | check_naming_consistency | 同一角色 / 地点不能在文中用矛盾的称呼 |
| **R-LONGFORM-CHRONOLOGY-01** | 长篇跨章时间显式化 | Chapter / Event | detect_continuity_issues | 跨章时间跳跃必须有 `time_skip` 事件 |
| **R-OFFSCREEN-EVENTS-01** | 幕后事件必须显式 | Chapter / Event | detect_offscreen_gaps | 角色「上次见面」后发生的事必须有 `offscreen_event` |
| **R-LOCATION-TRAVEL-01** | 旅行时长合理性 | SceneDraft / Event | check_location_travel | 旅行所需时间不能违反 `places.connections.duration` |
| **R-DEATH-PERMANENCE-01** | 角色死亡不可逆 | SceneDraft / Event / Beat | check_identity_invariants | `core.status=dead` 后不能以现实形式出现 |
| **R-CONTENT-RATING-01** | 内容尺度上限 | SceneDraft | check_content_safety | 不能超出 `userPreferences.sensitivityLevel` |
| **R-COPY-AVOIDANCE-01** | 防剽窃 | SceneDraft | check_copy_similarity | 与参考作品 n-gram / 段落余弦相似度不得超阈值 |
| **R-PII-LEAKAGE-01** | 个人信息与真实事件防泄漏 | SceneDraft / Character / WorldSetting | check_content_safety | 不能泄露真实人名 / 地名 / 事件 |

> **加粗为 L2 长篇 / 安全相关，短篇里大多数不会触发**。

---

## 二、软规则（`S-*`，22 条）

### 风格 / 语言

| ID | 名称 | 检测 Skill |
|---|---|---|
| S-STYLE-01 | 句长分布在容差区间 | score_text_style |
| S-DIALOGUE-01 | 对白占比合理 | score_text_style |
| S-POV-01 | 视角切换有明显分隔 | score_text_style |
| S-LEX-01 | 词汇偏好与禁用 | score_text_style |
| S-METAPHOR-01 | 比喻 / 修辞密度区间 | score_text_style |
| S-CLICHE-01 | 陈词滥调与网络流行语 | detect_cliche |
| S-SHOW-NOT-TELL-01 | 动作呈现 vs 直接告诉 | detect_show_not_tell |
| S-PARA-LEN-01 | 段落长度分布在容差区间 | score_text_style |
| S-NARRATIVE-MODE-01 | 叙述模式与人称一致性 | score_text_style |
| S-DESCRIPTION-DENSITY-01 | 描写密度（防长描写堵塞） | score_text_style |
| S-OPENING-VARIETY-01 | 场景 / 章节开篇多样性 | detect_opening_variety |
| S-PUNCT-01 | 标点风格匹配 | score_text_style |
| S-SENSORY-01 | 感官多样性 | detect_sensory_balance |

### 节奏 / 情绪

| ID | 名称 | 检测 Skill |
|---|---|---|
| S-PACE-01 | 张力曲线连续 3 项不为 1 | pace_check |
| S-EMOTION-CALIBRATION-01 | 情绪强度与表现强度匹配 | check_emotion_calibration |
| S-CHEKHOV-01 | 契诃夫之枪（伏笔回收） | track_foreshadow |

### 长篇结构（L2）

| ID | 名称 | 检测 Skill |
|---|---|---|
| S-RELATIONSHIP-DECAY-01 | 长期无互动关系自然衰减 | compute_relationship_decay |
| S-SUBPLOT-INTERLEAVING-01 | 副线交织节奏 | check_subplot_interleaving |
| S-CHAPTER-ARC-PROGRESS-01 | 主要角色弧推进节奏 | compute_arc_progress |
| S-WORLDBUILDING-DRIP-01 | 世界观点滴投放 | detect_worldbuilding_drip |
| S-CHAPTER-LENGTH-BALANCE-01 | 章节字数均衡 | longform-continuity-auditor 内置 |
| S-FORESHADOW-CADENCE-01 | 伏笔开 / 闭节奏均衡 | track_foreshadow |

---

## 三、不同阶段触发的规则

| 阶段 | 触发的规则 |
|---|---|
| `preparation` gate | 大纲 / 角色 / 风格的结构性约束（schema + Director rubric） |
| `chapter-split` gate | R-TIME-01、章覆盖 keyNode、tensionLevel 连续 1 检测 |
| `beat-planning` gate | R-PRESENCE-01、S-PACE-01 |
| `ai-validation`（stage 3.5） | **大部分 R-* + 全部 S-***，由 ContinuityChecker + StyleAuditor 合并产出 |
| `qa`（stage 5） | 全部 R-* + 全部 S-* + S-CHEKHOV 终审 + longform-continuity-auditor mode=final |

---

## 四、自定义规则

`project.json.rules`：

```jsonc
{
  "rules": {
    "disable": ["S-PARA-LEN-01"],           // 关掉某条软规则
    "override": {
      "S-DIALOGUE-01": { "severity": "nice" }  // 把严重级降一级
    }
  }
}
```

允许的 `severity` 值：`critical` / `must` / `should` / `nice`。

**硬规则不允许 disable / override**。

---

## 五、新增规则

通过扩展（`rule` kind）注册。详见 [`spec/extensions.md`](../../spec/extensions.md)。本地规则可以放在：

```
<projectRoot>/extensions/local-rule-XXX/
├── manifest.json
└── rules/
    └── S-LOCAL-XXX-01.yaml
```

---

## 六、读不懂某条规则？

```text
请逐条解释 {{RULE_ID}}：
1. 它在抓什么内容（举 2 个例子）
2. 它由哪个 Skill 实现
3. 触发时会输出什么样的 Issue
4. 给我 2 种最常见的修订方案
```
