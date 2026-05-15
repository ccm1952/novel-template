# 模板自带脚本

仓库根目录下 `scripts/` 提供面向作者的最小工具脚本。

| 脚本 | 作用 | 用法 |
|---|---|---|
| `new-novel.sh` | 在 `my-novels/<id>/` 下生成最小骨架并 `git init` 独立仓库 | `scripts/new-novel.sh <project-id> [title]` |

脚本面向 bash 4+ / macOS / Linux。所有脚本都是**幂等失败**：目标已存在则报错退出，绝不覆盖。

> 这里的脚本只做骨架。具体内容（世界 / 人物 / 大纲）仍由作者本人或 AI 通过填 `bible/*.json` 完成，详见 `docs/getting-started.md`。
