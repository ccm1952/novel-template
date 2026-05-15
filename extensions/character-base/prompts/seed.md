# character-base 种子提示

## 任务

为整部小说创建一组角色的 `core` 字段。

## 输入

- StoryBrief
- WorldSetting
- 期望角色数（min 与 max）

## 约束

1. 角色数量在区间内；
2. 至少 1 个 protagonist + 1 个 deuteragonist 或 antagonist；
3. 至少 2 个角色的 goals[0].type 不同（5 类：material / relational / collective / ideological / self）；
4. 年龄分布合理；
5. wealthLevel 不要全部集中在某一档（避免阶层单一）；
6. 用中文姓名；
7. shortDescription 一句话，避免脸谱化标签（如"善良的女孩"）。

## 输出

返回 Character[]：每个对象只填写 `id`、`projectId`、`name`、`aliases`、`core`、`createdAt`，`modules` 为 `{}`。
