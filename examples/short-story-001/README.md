# 示例：教室最后一排（short-story-001）

> 这是 `novel-template` 的一份**参考示例**，演示一份完整 Project 目录长什么样、各文件如何对应到规范。

## 关于本示例

- 类型：校园群像短篇
- 篇幅：3 章，每章 1-2 个场景，**骨架级填充**（每场景 200-400 字示意，不做精雕文学创作）
- 风格：`ext.style.campus-fresh`
- 角色：3 位（林晓、陈舟、苏倩）
- 目的：让用户 / 编排器实现者**看清楚**：
  - 一份 Project 完整的目录结构
  - Bible、chapters、beats、drafts、manuscript、state、reviews 之间如何联动
  - events.jsonl 怎么写、WorldSnapshot 怎么物化
  - 一次 HITL 审稿全过程长什么样

## 不是什么

- **不是**精雕的文学作品（正文是骨架文本，仅满足 schema + 关键事实）
- **不是**性能演示（章数少、并发也未刻意做）
- **不是**真实跑通 LLM 后的产物（events / scenes 都是手工填的，便于校验脚本静态验证）

## 目录速览

```
short-story-001/
├─ project.json             项目配置
├─ bible/                   故事圣经（世界 / 角色 / 关系 / 大纲 / 风格）
├─ chapters/                章节清单
├─ beats/                   每章节的节拍序列
├─ drafts/                  每场景的草稿（Markdown）
├─ manuscript/              合成后的章节正文
├─ state/                   编排器状态（events / current / snapshots / decisions）
└─ reviews/                 HITL 审稿会话
```

## 用法

任何 SDK / 编排器实现都可以拿这份 Project 当作"金标准"做：

1. **静态校验**：跑 `tests/test_example.py`，验证全部字段符合 schema；
2. **重放测试**：实现 `query_world_snapshot` 后，replay(events.jsonl) 应得到与 `state/current.json` 相同的 hash；
3. **HITL 集成测试**：用 `reviews/ch-ep02/session.json` 复演一次完整的 discuss → request_revision → accept 流程。

## 故事概要（剧透警告）

高三毕业前的三个周间黄昏，林晓 / 陈舟 / 苏倩三位同学在教室最后一排发生的零碎瞬间。没有狗血、没有告白；只有一些"也许若干年后回想起来才会觉得珍贵"的细节。最后一章高考前一天，陈舟在黑板上留下一道题的"特解"，林晓拍下，作为青春的纪念。
