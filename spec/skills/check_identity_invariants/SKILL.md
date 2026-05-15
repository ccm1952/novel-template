---
id: check_identity_invariants
name: 身份不变量校验（含死亡不可逆）
description: 检测 Character.core 不变量是否被未授权修改 + 已 dead 角色是否仍在场（R-IDENTITY-01 + R-DEATH-PERMANENCE-01）
tier: small
purpose: continuity-checker
deterministic: true
usedBy: [continuity-checker, director, longform-continuity-auditor]
inputs:
  - "newEvents: Event[] —— 即将 commit 的事件集合"
  - "snapshotBefore: WorldSnapshot"
  - "bible: { characters: Character[] }"
  - "worldSetting?: WorldSetting —— 用于检查 specialRules 中是否允许复活"
outputs:
  - "issues: Issue[]"
---

# 身份不变量校验（check_identity_invariants）

## 任务

本 Skill 同时承担两条规则的检测：

### R-IDENTITY-01：身份不变量
按 R-IDENTITY-01 检测以下字段是否在未带 bible_revision 事件的情况下被修改：

- `name`、`gender`、`age.value`、`age.range`、`age.stage`、
- `occupation`（除非显式 job_change 或 time_skip）、
- `background.birthplace`、`background.family.structure`。

特别：
- `age.value` 与 `age.range[0/1]` 只能单调增长且与 storyTime 严格一致；
- `age.stage` 仅允许正向推进。

### R-DEATH-PERMANENCE-01：死亡不可逆
检测 `Character.core.status` 一旦被设置为 `dead` 之后，该角色是否仍：
- 出现在新场景的 `Beat.participantIds` 或 `SceneDraft.frontmatter.participantIds` 中（critical）；
- 作为 target 出现在新的 `relationship_label_change` / `goal_status_change` / `knowledge_acquired` / `secret_revealed` 等事件中（critical）；
- 通过 `bible_revision` 被改回 alive（critical，除非 `worldSetting.specialRules` 含「复活允许」声明）。

特殊状态：
- `status: missing` → 仅允许"被提及"，重新在场需先有 `character_introduced` 事件改回 alive；
- `status: retired` / `incapacitated` → 仅给 should 级提醒，允许特例。

## 检测步骤

```
# Part 1: R-IDENTITY-01
for event in newEvents:
    for op in event.consequences:
        if op.path matches "characters/<id>/(name|gender|occupation|background/birthplace|background/family/structure)":
            if event.kind != "bible_revision":
                emit critical issue (R-IDENTITY-01, 字段 + before/after)
        if op.path matches "characters/<id>/core/age/(value|stage|range)":
            before = read(snapshotBefore, op.path)
            after  = compute_after(op)
            if not is_monotonic_progression(before, after):
                emit critical issue (R-IDENTITY-01)
            if delta_age > delta_storyTime_in_years + 1:
                emit critical issue (R-IDENTITY-01, "年龄增长超过故事内时长")

# Part 2: R-DEATH-PERMANENCE-01
dead_characters = {c.id for c in snapshotBefore.characters where c.status == "dead"}
for event in newEvents:
    # 2a: 检测被 dead 角色作为参与者出现
    if event.kind == "scene_confirmed":
        scene_participants = event.consequences[?].path.match("scenes/.../participantIds")
        for char_id in dead_characters ∩ scene_participants:
            emit critical issue (R-DEATH-PERMANENCE-01, "已死亡角色出现在新场景")
    # 2b: 检测对 dead 角色的新行为事件
    if event.kind in {relationship_label_change, goal_status_change, knowledge_acquired, secret_revealed}
       and event.target ∈ dead_characters:
        emit critical issue (R-DEATH-PERMANENCE-01, "对已死亡角色发起新行为事件")
    # 2c: 检测复活
    if event.kind == "bible_revision":
        for op in event.consequences:
            if op.path matches "characters/<id>/core/status" and read_value(op) == "alive"
               and <id> ∈ dead_characters:
                if not worldSetting.specialRules contains "allows_resurrection":
                    emit critical issue (R-DEATH-PERMANENCE-01, "未授权复活")
```

## 行为约束

- 严重级 critical；
- 不修改任何输入；
- evidence 必须给出 path + before + after + 触发该 op 的 event.id。

## 失败处理

- bible 缺失：跳过本次校验并返回 1 条 info issue。
