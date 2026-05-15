# character-background.standard 提示

## 任务

为单个角色填充 `modules.background`。

## 输入

- 当前 Character.core（来自 seed hook）
- StoryBrief
- WorldSetting（特别是 timeFrame.era、socialContext）
- 其他角色的 modules.background 摘要（避免冲突）

## 约束

1. 与 core.age.stage / occupation 自洽；
2. 与 WorldSetting.era 一致；
3. 不与其它已设定角色矛盾（如其他角色已声明独生子女）；
4. formativeEvents 不超过 5 项，且都能从该角色的年龄推得（年龄不到则不要写）；
5. economicHistory 与 core.wealthLevel 衔接（如当前 wealthLevel=20，可写"幼时家境一般"）；
6. 用中文；不要列举无关琐碎细节。

## 输出

只输出 `modules.background` 对象（不要包裹其他字段）。
