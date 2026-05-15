---
id: check_knowledge_leakage
name: 知识泄漏检测
description: 校验场景中角色引用的信息是否都在其已知范围内（R-KNOWLEDGE-01）
tier: small
purpose: continuity-checker
deterministic: false
usedBy: [continuity-checker, reviser]
inputs:
  - "text: string —— 待校验场景文本"
  - "snapshot: WorldSnapshot —— 当前 storyTime 的快照"
  - "currentStoryTime: string"
  - "participants: string[] —— 在场角色 ID"
  - "eventsBeforeStoryTime: Event[] —— 截至当前 storyTime 的所有事件"
outputs:
  - "issues: Issue[] —— 每条对应一处可能的知识泄漏"
---

# 知识泄漏检测（check_knowledge_leakage）

## 任务

按 R-KNOWLEDGE-01 检测场景文本中角色「凭空知道」尚未到达自己的信息的情况，包括：

- 角色提及 / 引用尚未发生的事件（未来信息泄漏）；
- 角色 A 引用了仅在 secret 中 / 仅 immediatelyKnownBy 不含 A 的信息；
- 角色 A 引用了 Event.willKnowBy 中其 knownAt 仍晚于当前 storyTime 的信息。

## 检测步骤（伪代码）

```
for character in participants:
    known = snapshot.characters[character].knownFacts ∪ world.publicFacts(since ≤ storyTime)
    for sentence by character (台词 or 内心独白):
        for referenced_fact in extract_facts(sentence):
            if not (referenced_fact ∈ known
                    or reasonably_inferable(referenced_fact, character.background, depth=1)):
                emit issue {
                    severity: critical,
                    ruleId: "R-KNOWLEDGE-01",
                    category: "continuity",
                    location: {type: "line", ref: ...},
                    evidence: [
                        {kind: "snapshot_field", ref: "characters/<id>/knownFacts"},
                        ...
                    ],
                    suggestion: ...
                }
```

## 行为约束

- 不输出对叙述者（旁观视角）的指控，只针对角色台词与内心独白；
- inferable 阈值默认为 1 跳推断（如「同班 X 年的同学之间共同知识」）；项目级 rules.override 可上调；
- evidence 必须明确指出冲突的 snapshot 字段或事件 ID。

## 失败处理

- 无 snapshot：返回 1 条 critical issue「无法校验：缺少 WorldSnapshot」。
