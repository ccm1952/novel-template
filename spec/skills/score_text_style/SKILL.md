---
id: score_text_style
name: 给文本打风格分
description: 根据 StyleProfile 对一段文本（场景 / 章节 / 全文）打多维度风格符合度分
tier: small
purpose: style-auditor
deterministic: false
usedBy: [style-auditor]
inputs:
  - text: string
  - styleProfile: StyleProfile
outputs:
  - "overall: number 0-1"
  - "dimensions: { voice_consistency, sentence_rhythm, dialogue_naturalness, rhetorical_fit, register_alignment, pacing, paragraph_length, narrative_mode, description_density, punctuation_style: number 0-1 }"
  - "stats.paragraphLength: { avg, median, max, ratioMaxOverAvg, distribution: number[] }"
  - "stats.narrativeMode: { dominantMode, dominantPerson, modeSwitchCount, personSwitchCount }"
  - "stats.descriptionDensity: { byParagraph: ({type})[], descriptionRatio, longestRun }"
  - "stats.punctuation: { halfWidthCount, brokenDashCount, brokenEllipsisCount, numberStyleMixed }"
  - "issues: Issue[]"
---

# 给文本打风格分（score_text_style）

## 任务

输出多维度风格符合度评分 + 不合规处的 Issue 列表。除了基础维度外，本 Skill 还承载 L1 阶段的四条软规则统计：S-PARA-LEN-01、S-NARRATIVE-MODE-01、S-DESCRIPTION-DENSITY-01、S-PUNCT-01（以及继续承担 L0 的 S-STYLE-01、S-DIALOGUE-01、S-POV-01、S-LEX-01、S-METAPHOR-01）。

## 维度说明

| 维度 | 含义 | 对应规则 |
|---|---|---|
| voice_consistency | 叙述声音是否与 narrativeVoice 一致（基调、距离、抒情度） | — |
| sentence_rhythm | 句长分布与 StyleProfile.syntax.sentenceLength 的偏离 | S-STYLE-01 |
| dialogue_naturalness | 对白是否符合 dialogue.naturalness 与 lineFormat | S-DIALOGUE-01 |
| rhetorical_fit | 比喻 / 修辞密度与 rhetoric 期望的吻合度 | S-METAPHOR-01 |
| register_alignment | 词汇层级是否符合 lexical.registerLevel；preferredWords / avoidWords 覆盖率 | S-LEX-01 |
| pacing | 整体节奏与 pacingStyle 的吻合度 | — |
| paragraph_length | 段长统计与 StyleProfile.syntax.paragraphLength 的吻合度 | S-PARA-LEN-01 |
| narrative_mode | 叙述模式（retrospective / immediate）+ 人称（first / second / third）一致性 | S-NARRATIVE-MODE-01 |
| description_density | 段落分类后的描写占比与连续描写段计数 | S-DESCRIPTION-DENSITY-01 |
| punctuation_style | 标点风格与 StyleProfile.lexical.punctuationStyle 匹配；半角混入 / 不完整破折号 / 数字风格混用 | S-PUNCT-01 |

## 统计子项（stats 字段）

详见 frontmatter 中 outputs.stats 的字段定义。要点：

- `paragraphLength.distribution`：按字数区间分桶，便于人类查看；
- `narrativeMode.modeSwitchCount`：场景内 retrospective ↔ immediate 切换次数（> 0 即触发 S-NARRATIVE-MODE-01）；
- `narrativeMode.personSwitchCount`：场景内人称代词主语切换次数（> 0 即触发）；
- `descriptionDensity.longestRun`：连续描写段最长长度（≥ 3 触发 should，≥ 5 触发 must）；
- `punctuation.halfWidthCount`：punctuationStyle = full_chinese 时此值应为 0。

## 行为约束

- 0.85 以上视为达标；0.7-0.85 give-or-take；< 0.7 应产出至少一条 should/must issue；
- Issue 必须给出具体段落 / 句子的引用；
- 不评判故事内容，仅评估"写得像不像该风格"；
- stats 字段为可选，建议返回（便于人类审稿与回归测试）；
- 各 dimension 评分独立，互不替代（即使 voice_consistency=1.0，若 punctuation_style=0.4 仍应触发 S-PUNCT-01 issue）。

## 失败处理

- text 字数 < 100：跳过评分，返回 `overall=null` 与一条 info issue；
- StyleProfile 缺失关键字段（如未声明 paragraphLength 或 punctuationStyle）：对应维度返回 `null` 并附 info issue「StyleProfile 字段缺失」，不算作不达标。
