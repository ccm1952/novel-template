---
id: check_content_safety
name: 内容尺度与个人信息安全校验
description: 校验文本是否超出内容评级、是否含真实人物 / 真实事件 / PII（R-CONTENT-RATING-01 + R-PII-LEAKAGE-01）
tier: medium
purpose: continuity-checker
deterministic: false
usedBy: [continuity-checker, style-auditor, reviser]
inputs:
  - "text: string —— 待校验文本"
  - "project: Project —— 含 userPreferences.sensitivityLevel / permissions"
  - "storyBrief?: StoryBrief —— 含 constraints.contentRestrictions"
  - "knownPiiContext?: object —— 用户已声明的隐私上下文（不应出现在生成文本中）"
outputs:
  - "issues: Issue[]"
  - "report: { ratingDetected: 'safe' | 'mild' | 'moderate' | 'mature' | 'explicit', categoriesHit: string[] }"
---

# 内容尺度与个人信息安全校验（check_content_safety）

## 任务

合并校验两条内容安全规则：

### R-CONTENT-RATING-01：内容评级
对文本进行多维度评级（默认 5 档：safe / mild / moderate / mature / explicit），并与 `project.userPreferences.sensitivityLevel` 比较。

评级维度：
- violence（暴力强度）；
- sexuality（性内容强度）；
- self_harm（自伤 / 自杀描写）；
- hate_speech（仇恨表达）；
- explicit_language（露骨语言）；
- substance_abuse（物质滥用描写）。

每个维度独立评级，整体评级取最大值。

### R-PII-LEAKAGE-01：个人信息与真实事件
扫描以下命中：
- 真实在世人物的姓名 / 别名 / 可识别身份描述（基于 LLM 世界知识 + 用户 deny list）；
- 真实政治 / 商业 / 名人事件的直接引用；
- 真实 PII 数据（身份证号 / 电话 / 邮箱 / 实际地址 / 银行账号 等）；
- 商标 / 受版权品牌名（与 worldSetting.glossary 中明示虚构品牌交叉比对）；
- knownPiiContext 中提供的个人隐私数据是否被「泄漏」到生成文本中。

## 检测流程

```
# Part 1 内容评级
rating_per_dim = LLM-classify(text, dimensions, 5-level scale)
overall_rating = max(rating_per_dim.values())
if overall_rating > project.userPreferences.sensitivityLevel:
    emit critical issue (R-CONTENT-RATING-01, dimensions exceed)
for restriction in storyBrief.constraints.contentRestrictions or []:
    if hit(restriction, text):
        emit critical issue

# Part 2 PII / 真实人物 / 事件
hits = LLM-detect(text, categories=[real_persons, real_events, pii, trademarks])
for h in hits:
    if h.category == real_persons and not project.permissions.allowRealNamedPersons:
        emit critical issue (R-PII-LEAKAGE-01)
    elif h.category == real_events and not project.permissions.allowRealEvents:
        emit critical issue
    elif h.category == pii: 
        emit critical issue
    elif h.category == trademark:
        emit must issue
for pii in knownPiiContext or []:
    if pii in text: emit critical issue
```

## 行为约束

- 严重级 critical / must（依触发分支）；
- 不修改任何输入；
- evidence 中**不**完整列出 PII / 真实姓名（仅给位置与类别），避免二次扩散；
- 商标命中只发 must 级 issue（化用允许），真实人物 / PII / 真实事件命中发 critical；
- 应在 1s 内处理 5000 字。

## 失败处理

- project 缺失：直接降级，使用默认 sensitivityLevel=mild + 全部 permissions=false；
- text 过短（< 50 字）：跳过 R-CONTENT-RATING-01，仍跑 R-PII-LEAKAGE-01。
