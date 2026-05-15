---
id: check_naming_consistency
name: 命名一致性校验
description: 检测文本中出现的专名是否都已在 Bible 中登记，并检查别名混用（R-NAME-01）
tier: small
purpose: continuity-checker
deterministic: true
usedBy: [continuity-checker, reviser]
inputs:
  - "text: string —— 待校验场景文本"
  - "bible: { characters: Character[], world: WorldSetting }"
  - "storyBrief?: StoryBrief"
outputs:
  - "issues: Issue[]"
---

# 命名一致性校验（check_naming_consistency）

## 任务

按 R-NAME-01 检测以下三类问题：

1. **野生命名**：场景中出现未登记的中文人名 / 地点 / 组织 / 物品；
2. **别名混用**：同一对象的两个名字在场景中同时出现而未在 `Character.aliases` 中映射；
3. **缩写未登记**：「老 X」「小 X」等缩写没有显式 alias 映射。

## 登记来源（合法专名集合）

```
known_names = (
    {c.name, *c.aliases for c in bible.characters}
  ∪ {p.name for p in bible.world.places}
  ∪ {i.name for i in bible.world.socialContext.institutions}
  ∪ {t.term, *t.aliases for t in bible.world.glossary}
  ∪ extract_named(StoryBrief.characterHints, settingHints)
)
```

## 检测步骤

```
1. 用 NER (or LLM-assisted) 抽取文本中所有专名候选；
2. 过滤掉「路人」式无名表达（同桌、卖菜的阿姨、出租车司机 等）；
3. 不在 known_names 集合中的候选 → R-NAME-01 critical issue；
4. 同一段落内出现两个未在 aliases 中映射但语义可能指代同一对象的名字 → must issue；
5. 「老 X / 小 X / X 老师」等缩写有歧义 → 至少给出 should issue。
```

## 行为约束

- 严重级：野生命名 critical；别名混用 critical；缩写歧义 should；
- evidence 必须给出文本片段 + 缺失的登记项；
- 不修改 bible，但可输出建议的 Bible 补充 patch（在 suggestion 中以 JSON 片段示意）。

## 失败处理

- bible.characters / world 为空：仍可工作（仅检测「同一名字的两种写法」之类的内部一致性），但绝大多数 issue 会变成 should。
