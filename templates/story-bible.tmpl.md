# 故事圣经填空表

> 这是创建一部新小说时的人类辅助模板。最终 artifact 必须以 JSON 形式落入 `bible/world.json`、`bible/characters/*.json`、`bible/relationships.json`、`bible/outline.json`、`bible/style.json`。

---

## 一、立项 StoryBrief

| 字段 | 内容 |
|---|---|
| 项目 ID | `{{projectId}}` |
| 标题 | `{{title}}` |
| 题材 / 子题材 | `{{genre}}` / `{{subgenres}}` |
| 篇幅类别 | flash / short / novella / novel |
| 目标字数 | `{{targetWords}}` |
| 语言 | zh-CN |
| 主题关键词 | `{{themes}}` |
| 一句话设定（premise） | `{{premise}}` |
| 目标读者 | `{{targetAudience}}` |
| 风格倾向 | 偏好的风格扩展 ID： |
| 结局倾向 | happy / bittersweet / tragic / open / neutral / twist |
| 必须出现 | `{{mustInclude}}` |
| 必须避免 | `{{mustAvoid}}` |

---

## 二、世界观 WorldSetting

### 时空

- 时代：`{{era}}`（如 当代中国 / 民国 / 近未来）
- 故事开始时间：`{{storyTimeStart}}`
- 故事结束时间：`{{storyTimeEnd}}`

### 主要地点

| ID | 名称 | 类别 | 描述 / 气氛 |
|---|---|---|---|
| `loc-xxx-001` | | | |
| `loc-xxx-002` | | | |

### 社会环境

`{{socialContext}}`

### 特殊规则（如有）

| ID | 名称 | 描述 | 适用范围 |
|---|---|---|---|

### 术语表（仅反复出现的）

| 术语 | 定义 | 别名 |
|---|---|---|

### 母题 / 反复出现的意象

- `{{motif1}}`
- `{{motif2}}`

### 禁忌

- `{{tabu1}}`

---

## 三、角色 Character[]

> 每位角色独立一份。下面是单个角色的填空表。

### Character `ch-001`

#### 核心字段

- 姓名：
- 别名 / 绰号：
- 在故事中的功能（roleInStory）：protagonist / deuteragonist / antagonist / foil / mentor / supporter / minor
- 性别：female / male / non_binary / unspecified
- 年龄阶段：child / teen / young_adult / adult / middle_aged / elder
- 具体年龄或区间：
- 职业 / 学生身份：
- 一句话标签：
- 核心价值观：
- 物质水平 0-100：
- 社会地位 0-100：

#### 模块（modules）

**background**：
- 出生地：
- 家庭：
- 教育：
- 关键经历：
- 形成性关系：

**personality.bigfive**：
- Openness：
- Conscientiousness：
- Extraversion：
- Agreeableness：
- Neuroticism：

**personality.mbti**：
- MBTI 类型：

**appearance**：
- 外形：
- 体态：
- 气质：
- 着装风格：

**speech**：
- 用词层级：
- 口头禅：
- 修辞偏好：
- 对白特征：

**arc**：
- 起点状态：
- 中间转折：
- 终点状态：

**trajectory**：
- 主线发展：
- 可能的分支 1：
- 可能的分支 2：

#### 核心目标 goals

| ID | 描述 | 类型 | 优先级 | 状态 | 障碍 |
|---|---|---|---|---|---|
| `goal-xxx-001` | | material / relational / collective / ideological / self | 0.x | active | |

---

## 四、关系 Relationship[]

> 角色对角色，每对一行（注意有向）。

| from | to | label | trust | affection | respect | dependency |
|---|---|---|---|---|---|---|
| ch-001 | ch-002 | acquaintance | 0.1 | 0.0 | 0.3 | 0.0 |

---

## 五、大纲 StoryOutline

### 结构：three_act / five_act / kishotenketsu / hero_journey / vignette

### 一句话故事概述（logline）

`{{logline}}`

### 主题（继承自 brief）

### 核心冲突

`{{centralConflict}}`

### 三幕（短篇默认）

| Act | 名称 | 叙事目的 | 包含节点 ID |
|---|---|---|---|
| act-01 | 起 | | |
| act-02 | 承 / 转 | | |
| act-03 | 合 | | |

### 关键节点 nodes

| ID | kind | 摘要 | 期望 storyTime | 参与者 | 地点 | 张力 1-5 | 是否 keyNode |
|---|---|---|---|---|---|---|---|
| `node-001` | hook | | | | | | true |
| `node-002` | inciting_incident | | | | | | true |
| `node-mid` | midpoint | | | | | | true |
| `node-clim` | climax | | | | | | true |
| `node-end` | ending | | | | | | true |

### 结局 ending

- 对应节点 ID：`node-end`
- 描述：
- 基调：happy / bittersweet / tragic / open / neutral / twist
- 每位主角的终态：

---

## 六、风格 StyleProfile

- 底层扩展 ID：`ext.style.<选一个>`（campus-fresh / cold-restrained / witty-colloquial）
- 人称（pov）：first / third_limited / third_omniscient / second / mixed
- 时态：past / present / mixed
- 基调关键词：
- 句长偏好（preferredAvg）：
- 对白比偏好：
- 修辞密度偏好：
- 用户额外说明：
