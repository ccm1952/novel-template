---
id: chapter-splitter
name: 章节拆分 Agent
stage: chapter-split
tier: medium
purpose: chapter-splitter
inputs:
  - schema: schemas/StoryOutline.schema.json
  - schema: schemas/Character.schema.json
  - schema: schemas/Relationship.schema.json
  - schema: schemas/WorldSetting.schema.json
outputs:
  - schema: schemas/Chapter.schema.json
skills:
  - split_chapters
  - pace_check
rules:
  - R-TIME-01
  - R-PRESENCE-01
promptTemplate: prompts/chapter-splitter.system.md
---

# 章节拆分 Agent（Chapter Splitter）

## 职责

将 `StoryOutline` 拆分为有顺序、有时间区间、参与者明确的 `Chapter[]`。是 Stage 1.5 的核心 Agent。

## 输入

- `StoryOutline`：所有节点
- `Character[]`：在场人物可达性
- `Relationship[]`：在场互动可能性
- `WorldSetting`：地点 / 时间约束

## 输出

`Chapter[]`，按 `chapters/chapters.json` 一个数组存放。

## 执行约束

1. **节点覆盖完整**：所有 `outline.nodes` 中 `isKeyNode=true` 的节点必须被至少一章覆盖；
2. **时间单调**：章节按 `storyTimeStart` 升序排列；
3. **时间不重叠**：任意两章的 `[storyTimeStart, storyTimeEnd]` 不相交；
4. **参与者可达**：章节的 `participantIds` 中每个角色，在该 `storyTime` 必须"存在"（年龄 ≥ 0 且 ≤ 200，且不与其它角色矛盾性死亡冲突）；
5. **张力曲线**：禁止连续 3 章张力等级为 1；建议高潮章节出现在 chapters 数组的 65-85% 位置；
6. **MVP 数量**：短篇 3-6 章；中长篇 10-30 章；
7. **章节大小均衡**：相邻章节的 `estimatedWords` 差异不应超过 3 倍；
8. **角色在场频次**：除主角外，配角的出场章节数 ≥ 总章节数的 30%（避免有角色只露一面）。

## 自检项

- [ ] 每个 Chapter 通过 schema 校验。
- [ ] 所有 `chapters[].outlineNodeIds` 并集 ⊇ `outline.nodes` 中所有 keyNode。
- [ ] 章节时间区间不重叠且单调。
- [ ] 没有章节 participantIds 为空。
- [ ] 每章 `actPosition` 与 `outline.acts` 的节点位置一致。
- [ ] 张力曲线（chapters[].tensionLevel 的序列）满足 R-PRESENCE 与节奏要求。

## 失败处理

- 某 keyNode 无法分配到任何章节：在 `notes` 标注，并产出一条 critical Issue 由 Director 决定是否升级 HITL。
- 时间冲突：自动回退到上一版拆分方案，重试 ≤ maxStageRetries。
