---
id: check_beat_hook_chain
name: Beat 链 hook 衔接校验
description: 规划层校验相邻 Beat 的 opening/closingHook 不重复进场、时间跳跃一致
tier: deterministic
usedBy: [beat-planning, beat-review, beat-planner]
---

# Beat 链校验

在 `review-beats --accept` 前拦截：

- 相邻 hook 重复「进厅」类动作（R-BEAT-HOOK-ENTRY-01）
- 前 beat 含「日后」但下一 beat 同日 storyTime（R-BEAT-TIME-SKIP-01）
- 相邻 Beat 均分配「主角回应退婚」（R-BEAT-RESOLUTION-DUP-01）

写后：`check_beat_scope_bleed`（R-BEAT-SCOPE-BLEED-01）、`R-INTRA-CHAPTER-RESOLUTION-01`（同章重复撕约/三年之约）

实现：`runtime/beat_chain.py`
