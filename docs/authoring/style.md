# 风格（StyleProfile）

> 决定 SceneWriter 写出来的句子长什么样。是 Bible 里**最影响读感**的一份。

---

## 一、这个文件长什么样

- **位置**：`<projectRoot>/bible/style.json`
- **schema**：[`spec/schemas/StyleProfile.schema.json`](../../spec/schemas/StyleProfile.schema.json)
- **参考实例**：[`examples/short-story-001/bible/style.json`](../../examples/short-story-001/bible/style.json)
- **谁写**：`StyleCurator`（Stage 1）
- **谁读**：`SceneWriter`（写作时）/ `StyleAuditor`（校验时）

风格档案分两层：
- **底层**：由 `extensionRef` 指向一个 `ext.style.*` 扩展，提供默认值；
- **上层**：本 JSON 文件里的字段，对默认值做**叠加 / 覆盖**。

---

## 二、内置风格扩展

| ID | 适合 |
|---|---|
| `ext.style.campus-fresh` | 校园 / 青春 / 日常 / 微抒情 |
| `ext.style.cold-restrained` | 冷峻 / 克制 / 犯罪 / 心理悬疑 |
| `ext.style.witty-colloquial` | 都市 / 喜剧 / 第一人称 / 接地气 |

详见 [`extensions.md`](extensions.md) 与各扩展自己的 `EXTENSION.md`。

---

## 三、用 AI 操作

### 3.1 选风格 + 调整

```text
请按 spec/agents/style-curator.md 担任 StyleCurator。
写 bible/style.json：
- extensionRef: ext.style.campus-fresh
- pov: third_limited
- tense: past
- 在底层基础上叠加：tone 加「克制」，lyricism = 0.5（中等抒情）
- preferredWords 增加：铃声、走廊、黄昏、粉笔
- avoidWords 增加：卧槽、破防、绝绝子（防网络词）
- sentenceLength.preferredAvg = 22, tolerance = 6
- userPreferences.extraNotes 写："严格遵守不说出口的原则"
完成后用 schema 自检。
```

### 3.2 改风格走向

```text
当前风格太抒情。请把 bible/style.json 改为：
- lyricism 从 0.5 改为 0.3
- metaphorDensity 从 0.25 改为 0.15
- syntax.shortSentenceRatio 从 0.4 提到 0.5
- 加 avoidDevices: ["大段心理独白", "感叹号"]
改完用 schema 自检。
```

### 3.3 切换底层风格

```text
我决定把基调从 campus-fresh 换成 cold-restrained。请：
1. 把 bible/style.json 的 extensionRef 改为 ext.style.cold-restrained
2. 把 project.json.enabledExtensions 替换风格扩展
3. 重新评估 preferredWords / avoidWords / tone，让它符合冷峻克制
4. 标记此次变更为 bible_revision 事件
```

---

## 四、关键字段

### 4.1 必填字段

```jsonc
{
  "id": "style-001",
  "projectId": "my-first-novel",
  "createdAt": "2026-05-10T12:30:00Z",
  "extensionRef": "ext.style.campus-fresh",
  "pov": "third_limited",                  // first / third_limited / third_omniscient / second / mixed
  "tense": "past"                           // past / present / mixed
}
```

### 4.2 叙述声音 `narrativeVoice`

```jsonc
{
  "formality": "neutral",                   // very_informal / informal / neutral / formal / very_formal
  "tone": ["温暖", "克制", "微抒情"],
  "humor": "dry",                           // none / dry / playful / absurd / satirical
  "lyricism": 0.5,                          // 0-1，越高越爱比喻
  "distance": "neutral"                     // very_close / close / neutral / distant / panoramic
}
```

### 4.3 词汇 `lexical`

```jsonc
{
  "registerLevel": "written_neutral",       // spoken_casual / spoken_neutral / written_neutral / literary / classical
  "preferredWords": ["铃声", "走廊"],
  "avoidWords": ["卧槽", "破防", "yyds"],
  "punctuationStyle": "standard_zh"         // standard_zh / minimal_zh / experimental / standard_en
}
```

> `avoidWords` 是 `S-LEX-01` 的硬约束，**抓得很严**。要让 AI 不写"绝绝子"就放这里。

### 4.4 语法 `syntax`

```jsonc
{
  "sentenceLength": { "preferredAvg": 22, "tolerance": 6, "shortSentenceRatio": 0.4 },
  "paragraphLength": { "preferredAvg": 5, "tolerance": 2 },
  "dialogueRatio": { "min": 0.25, "max": 0.45 }
}
```

`S-STYLE-01` / `S-PARA-LEN-01` / `S-DIALOGUE-01` 都读这里。

### 4.5 修辞 `rhetoric`

```jsonc
{
  "preferredDevices": ["环境衬托", "细节复现", "对比留白"],
  "avoidDevices": ["夸张对比", "宏大议论"],
  "metaphorDensity": 0.25                    // 0-1
}
```

### 4.6 对白 `dialogue`

```jsonc
{
  "naturalness": 0.7,                        // 0-1，越高越口语
  "tagStyle": "minimal",                     // minimal / standard / colorful
  "useActionBeats": true,                    // 用动作代替"他说"
  "lineFormat": "quoted_zh"                  // quoted_zh / em_dash / no_quotes
}
```

### 4.7 `exampleSnippets[]`：示例段

```jsonc
[
  {
    "id": "snip-001",
    "tags": ["开场", "黄昏"],
    "sceneType": "atmosphere",
    "text": "傍晚的教室里只剩下他一个人……"
  }
]
```

SceneWriter 会做 retrieval（`retrieve_style_examples`），按场景类型取最贴近的范文当语气示范。**这是让 AI 写得"像你想要的样子"最直接的手段**。

### 4.8 `userPreferences`

```jsonc
{
  "sensitivityLevel": "moderate",            // mild / moderate / explicit
  "extraNotes": "本作严格遵守不说出口的隐性原则。"
}
```

`sensitivityLevel` 关联 `R-CONTENT-RATING-01`（L2 引入）：

- `mild`：少儿适宜
- `moderate`：通用成人内容，允许低烈度暴力 / 朦胧情感
- `explicit`：允许较具体描写（仍受 `tabu` 与年龄红线约束）

---

## 五、效果调优 cheatsheet

| 想做的效果 | 建议字段 |
|---|---|
| 更冷峻 | `lyricism ↓`, `metaphorDensity ↓`, `sentenceLength.preferredAvg ↓`, `tone += ["克制"]` |
| 更抒情 | `lyricism ↑`, `metaphorDensity ↑`, `rhetoric.preferredDevices += ["环境衬托"]` |
| 更紧凑 / 节奏快 | `shortSentenceRatio ↑`, `paragraphLength.preferredAvg ↓`, `pacingStyle: "tight"` |
| 更松弛 | `paragraphLength.preferredAvg ↑`, `dialogueRatio.max ↓`，加 `pacingStyle: "lyrical"` |
| 多对白 | `dialogueRatio.min ↑`, `dialogue.naturalness ↑`, `useActionBeats: false` |
| 防网络流行语 | `avoidWords` 加齐 + `S-CLICHE-01` 保持开启 |

---

## 六、想做某事

| 你想做的事 | 怎么做 |
|---|---|
| 把风格档案当人物特化 | 不要在 style.json 做。**人物口吻**写在 `Character.modules.speech`；style 是全篇基调 |
| 给特殊章节单独风格 | MVP 不支持每章风格；可在该章 Beats 的 `notes` 写"本章基调更冷"，由 SceneWriter 临时调 |
| 防 AI 写"心如刀绞"这种陈词 | `avoidDevices` 加"陈词滥调"；同时 `S-CLICHE-01` 必须开启 |
| 改完 style 后老草稿不符合 | 触发 `bible_revision` 后，让 Reviser 按新 style 整章重审 |

---

## 七、常见坑

- **`extensionRef` 没启用对应扩展**：`project.json.enabledExtensions` 必须有同 ID。Orchestrator 在 `strictExtensions=true` 时会拒。
- **`pov` 与 Chapter / Beat 的 pov 冲突**：style.pov 是**默认**，章 / Beat 可以单独指定（如某章用第一人称插入）；但跨章人称跳得太多会触发 `S-NARRATIVE-MODE-01`。
- **`avoidWords` 太长 (> 50)**：影响 LLM 提示拼装。一般 < 30 个最关键的即可。
- **`metaphorDensity` 过高 (> 0.5)**：会触发 `S-METAPHOR-01` 软规则。文学性强不等于密集比喻。
- **`exampleSnippets` 太多或太长**：retrieval 找不准。每条 1–3 句、总数 5–15 条最佳。

---

## 下一步

- 想看每条规则在抓什么 → 去 [`../reference/rules-catalog.md`](../reference/rules-catalog.md)
- 想做新风格扩展 → 看 [`extensions.md`](extensions.md) 与 [`spec/extensions.md`](../../spec/extensions.md)
