# character-arc.three-stage 提示

调用 `generate_character_arc` Skill 为单个角色生成三段式弧线。

## 输入

- Character（含 core + modules.background + modules.personality）
- desiredEndState：若 StoryOutline 已存在则取 ending.characterEndStates[thisCharacterId]；否则按 themes 推断
- storyTimeFrame：从 StoryBrief / WorldSetting 推断

## 约束

- 短篇 1-2 个转折；中长篇 3-5 个；
- 至少 1 个 turningPoint 含反向波动（trait 中某项有负值，或 expectedEffect.wealth < 0）；
- shape 与 themes 一致；
- 转折按 storyTime 升序。

## 输出

仅输出 `modules.arc` 对象。
