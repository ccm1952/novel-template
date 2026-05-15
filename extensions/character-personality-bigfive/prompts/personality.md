# character-personality.bigfive 提示

为单个角色填充 `modules.personality.bigfive`。

## 输入

- Character.core
- Character.modules.background（如已生成）

## 任务

1. 给出 Big Five 五维数值（0-1）；
2. 给出 localTraits（中文 key，-1 到 1）：默认含「内敛-张扬」「理想-务实」，可加 1-2 个其它维度；
3. 给出 dominantTraits：3-5 个最显著的特质标签（中文）；
4. 必须与 background 中的关键事件自洽（如多次被背叛 → 低 agreeableness、高 neuroticism）。

## 输出

仅输出 `modules.personality.bigfive` 对象。
