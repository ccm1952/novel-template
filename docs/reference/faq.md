# 常见问题（FAQ）

按"出现频率从高到低"排。

---

## 一、写作流程

### Q1: 我没写过小说，从哪开始？

把 `examples/short-story-001/` 当成你的样板。一边读 [`getting-started.md`](../getting-started.md)，一边对照 `examples/short-story-001/` 的对应文件看一眼，你就知道每个字段大概该填什么。

### Q2: AI 写到一半我不满意整章，能让它从头重写吗？

可以。在该章的 `review-session.json` 写一条 `human` 消息说明，然后用 `scope: chapter` 的 RevisionBrief 让 Reviser 整章重写。详见 [`authoring/hitl.md`](../authoring/hitl.md) 的「动作 B」。

### Q3: 章节已经 `PERSISTED` 了，还能改吗？

可以但代价高：

1. 追加一条 `chapter_rollback` 事件（**不能**手删 manuscript）；
2. 旧版被归档到 `manuscript/.archive/<timestamp>/`；
3. 该章 status 回到 `PLANNED`；
4. 重物化 `state/current.json`；
5. 后续章节如果引用了被撤章的衍生事实，可能也需要回滚。

不到万不得已不要做。**HITL 阶段是更便宜的修正窗口**。

### Q4: 怎么从结局往前写？

让 PlotArchitect 倒推：先在 `outline.json.ending` 写好结局 + `characterEndStates`，再让它生成 nodes。prompt 见 [`reference/ai-prompts-cookbook.md`](ai-prompts-cookbook.md) §2.4。

### Q5: 想中途改结局怎么办？

修改 `bible/outline.json.ending` + 受影响 nodes → 追加 `bible_revision` 事件 → 让 ContinuityChecker 扫一遍已落盘章节，报告哪些与新结局矛盾。

---

## 二、配置 / 校验

### Q6: 跑 `tests/run_all.py` 报错怎么办？

报错通常是 schema 不通过。让 AI：

```text
跑 python tests/run_all.py，把所有 FAILED 的测试与第一条错误信息复制给我。
按错误信息逐项修改。
```

`tests/` 是**模板本身**的校验，**不是**你 my-novels/ 项目的校验。模板挂了说明你不小心改了 spec/ 或 extensions/。

### Q7: 怎么校验 my-novels/ 下的项目？

模板没自带项目级校验脚本（MVP 阶段）。让 AI：

```text
请用 tests/utils.py 的 build_validator() 把 spec/schemas/ 全部加载，
然后逐文件校验 my-novels/{{PROJECT_ID}}/ 下所有 *.json。
报告所有不通过的字段。
```

或者直接看 [`reference/ai-prompts-cookbook.md`](ai-prompts-cookbook.md) §6.1。

### Q8: `strictExtensions=true` 与 `false` 有什么区别？

| 设置 | 行为 |
|---|---|
| `true` | 启用扩展 + 严格校验：modules 命名空间不在已注册扩展中 → 拒 |
| `false` | 启用扩展 + 宽松：未注册的 modules 字段也允许，schema validate 仍走 additionalProperties: true |

建议**永远 true**。`false` 只是为了允许"先写后注册"的实验流程。

### Q9: 模板升级了我怎么办？

1. 看模板的 `CHANGELOG.md`，关注 `## [未发布]` 与 `BREAKING` 标记；
2. 你的 `my-novels/<project>/project.json.specVersion` 还是旧的，仍能跑（编排器会兼容）；
3. 想升级：改 `specVersion` 到新版本号，让 AI 按 `spec/persistence.md` 的「版本迁移」执行 schema 迁移。

---

## 三、内容 / 风格

### Q10: AI 写得太"网络流行语"了怎么办？

去 `bible/style.json` 的 `lexical.avoidWords` 加齐这些词；同时确保 `S-CLICHE-01` 没被 disable。重跑该章的 AI 自检。

### Q11: 角色说话不像设定的人怎么办？

检查 `bible/characters/<id>.json` 的 `modules.speech`：

- `preferredWords` / `avoidWords` 是否填了？
- `catchphrases` 有没有？
- `dialogueLength` 设的是 `short` 还是 `long`？
- `rhetoric` 给了吗？

填全后，让 AI 跑 `voice_consistency_check` 校验。

### Q12: 想写敏感场景怎么办？

改 `bible/style.json.userPreferences.sensitivityLevel`：

| 值 | 允许范围 |
|---|---|
| `mild` | 少儿适宜，几乎无敏感内容 |
| `moderate`（默认） | 低烈度暴力 / 朦胧情感 |
| `explicit` | 较具体的描写（仍受 `tabu` / 年龄红线约束） |

**永远不能突破** `world.tabu[]` 和 `R-CONTENT-RATING-01` 的硬性禁区（如未成年人不当亲密关系、详细自伤等）。

### Q13: AI 反复犯同一个错怎么办？

三选一：

1. **改 prompt**：明确告诉它要避免的具体行为；
2. **改 Bible**：在 `style.json` / `character.json` 加更精确的约束；
3. **加规则**：本地注册一条 `soft` 规则做精确检测。

---

## 四、扩展 / 高级

### Q14: 我能用自己的 LLM 吗？

可以。模板抽象了 LLM 接口（[`spec/llm-contract.md`](../../spec/llm-contract.md)）。任何实现该 contract 的工具链都能跑。MVP 阶段，**你不用关心**，只要你的 AI 工作台能读本仓库的 prompt 就行。

### Q15: 怎么让两章并行写？

MVP 不支持。`spec/multi-tenant.md` 留了接口；并行写作放在 0.3.x 版本（Scheduler + Merger）。

### Q16: 能把我的项目分享给别人吗？

可以。`my-novels/<your-project>/` 是独立 Git 仓库，直接 push 到 GitHub。但**别忘了** `templateRoot` 是相对路径，对方需要把模板仓库 clone 到同样的相对位置，或者改用环境变量 `NOVEL_TEMPLATE_ROOT`。

### Q17: 能脱离模板单独跑吗？

不能。`project.json.templateRoot` 必须指向一份有效的模板仓库，因为 Agent / Skill / Rule / Schema 都从模板加载。

---

## 五、应急

### Q18: 我误删了 `state/current.json`

最简单的修复：

```text
请基于 spec/orchestrator/event-replay.md 重放 state/events.jsonl，
重建 state/current.json，并校验它符合 WorldSnapshot.schema.json。
```

只要 events.jsonl 完整，current.json 是 100% 可重建的。

### Q19: events.jsonl 某一行格式坏了

events.jsonl 是 append-only **但允许编辑当前坏行**修复 JSON 语法错误。**绝对不要**删行或改 `realIndex`。修完跑一次回放校验（[`ai-prompts-cookbook.md`](ai-prompts-cookbook.md) §6.2）。

### Q20: git 历史里某一章被我误推上去了，要撤回

模板不管 git 历史。这是你 my-novels/ 项目仓库的事。`git reset` / `git filter-branch` 走 git 的常规流程。

### Q21: 模板自己跑测试也不过

```bash
cd /Users/chen/Desktop/Dev/novel-template
python tests/run_all.py
```

不过的话：

- 你最近改过 `spec/` / `extensions/` / `examples/` 中的某文件 → 回滚或修复；
- Python 依赖没装 → `pip install -r tests/requirements.txt`；
- 实在不会，把第一条 FAILED 输出贴给 AI 让它解释。

---

## 六、没列在这里？

把问题贴给 AI，并明确：

> 上下文：novel-template 仓库；我的项目在 my-novels/{{PROJECT_ID}}/。
> 我做了什么：...
> 出现了什么：...
> 期望：...

AI 几乎都能给出可执行的方案。
