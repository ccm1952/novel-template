#!/usr/bin/env bash
# 在 my-novels/ 下创建一个新的小说项目骨架。
#
# 用法：
#   scripts/new-novel.sh <project-id> [title]
#
# 示例：
#   scripts/new-novel.sh my-first-novel "（暂定）十八岁的夏天"
#
# 脚本行为：
#   1. 在 my-novels/<project-id>/ 下创建 spec/project-layout.md 中定义的最小骨架目录；
#   2. 生成最小可用的 project.json（specVersion / templateRoot 自动填好）；
#   3. 生成空的 bible / chapters / beats / drafts / manuscript / state / qa / delivery 目录；
#   4. 默认启用 ext.character.base + 三档人格 / 外观 / 语言 / 弧线扩展 + ext.style.campus-fresh；
#   5. git init 一个独立仓库（与模板仓库解耦）。
#
# 不做的事：
#   - 不写 world / characters / outline 等具体内容（由作者或 AI 后续填充）；
#   - 不安装任何依赖；
#   - 不创建远端仓库。

set -euo pipefail

PROJECT_ID="${1:-}"
TITLE="${2:-（未命名）}"

if [[ -z "${PROJECT_ID}" ]]; then
  echo "用法: $0 <project-id> [title]" >&2
  echo "示例: $0 my-first-novel \"（暂定）十八岁的夏天\"" >&2
  exit 1
fi

if ! [[ "${PROJECT_ID}" =~ ^[a-zA-Z0-9_-]{1,64}$ ]]; then
  echo "project-id 仅允许字母 / 数字 / 下划线 / 短横线，长度 1-64。" >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TEMPLATE_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
TARGET_PARENT="${TEMPLATE_ROOT}/my-novels"
TARGET_DIR="${TARGET_PARENT}/${PROJECT_ID}"

if [[ -e "${TARGET_DIR}" ]]; then
  echo "目标目录已存在：${TARGET_DIR}" >&2
  echo "请换一个 project-id，或先备份 / 删除该目录。" >&2
  exit 1
fi

mkdir -p "${TARGET_DIR}"
cd "${TARGET_DIR}"

mkdir -p \
  bible/characters \
  bible/.history \
  chapters \
  beats \
  drafts \
  manuscript \
  state \
  state/snapshots \
  qa \
  delivery \
  extensions

NOW="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

cat > project.json <<JSON
{
  "id": "${PROJECT_ID}",
  "title": "${TITLE}",
  "language": "zh-CN",
  "genre": "（待定）",
  "targetWords": 8000,
  "lengthCategory": "short",
  "synopsis": "（一句话故事概要，待补全）",
  "createdAt": "${NOW}",
  "updatedAt": "${NOW}",
  "specVersion": "0.1.0",
  "templateRoot": "../..",
  "enabledExtensions": [
    "ext.character.base@^0.1.0",
    "ext.character.background.standard@^0.1.0",
    "ext.character.personality.bigfive@^0.1.0",
    "ext.character.appearance@^0.1.0",
    "ext.character.speech-habits@^0.1.0",
    "ext.character.arc.three-stage@^0.1.0",
    "ext.style.campus-fresh@^0.1.0"
  ],
  "rules": { "disable": [], "override": {} },
  "hitl": {
    "enabled": true,
    "granularity": "chapter",
    "maxDiscussionRounds": 6,
    "autoAcceptIfNoIssue": false
  },
  "trace": { "enabled": false, "redactPrompts": false },
  "runtime": {
    "maxConcurrentLlmCalls": 3,
    "maxStageRetries": 2,
    "maxRevisionRounds": 3,
    "aiValidationCriticalThreshold": 0,
    "aiValidationScoreThreshold": 0.75,
    "qaScoreThreshold": 0.8,
    "strictExtensions": true,
    "tokenBudget": 500000
  },
  "llm": {
    "tiers": {
      "small":  { "purpose": ["voicer", "continuity-checker", "style-auditor", "reviewer-liaison"] },
      "medium": { "purpose": ["intake", "world-builder", "character-designer", "chapter-splitter", "beat-planner", "scene-writer", "reviser"] },
      "large":  { "purpose": ["plot-architect", "director"] }
    }
  },
  "style": "ext.style.campus-fresh",
  "author": { "id": "me", "name": "你的名字" },
  "tags": [],
  "notes": "由 scripts/new-novel.sh 生成。请按需修改 enabledExtensions / style / genre 等字段。"
}
JSON

cat > README.md <<MD
# ${TITLE}

> 由 \`novel-template\` 模板生成的小说项目，project-id = \`${PROJECT_ID}\`。

## 开始
1. 用 AI 调用 \`Intake Agent\`（或自己写）填好 \`bible/world.json\` / \`bible/characters/*.json\` / \`bible/outline.json\`。
2. 跟随 \`spec/pipeline.md\` 的阶段流水线推进。
3. 章节级强制 HITL：AI 写完会暂停等你审稿。

## 关键文档
- 模板根目录 → \`docs/getting-started.md\`
- 配置说明 → \`docs/authoring/project-setup.md\`
- 各 schema → \`spec/schemas/\`
MD

cat > .gitignore <<'GIT'
# 运行时产物
state/.lock
trace/

# 本地编辑器
.idea/
.vscode/
.DS_Store

# Python 虚拟环境
.venv/
__pycache__/
GIT

if command -v git >/dev/null 2>&1; then
  git init -q
  git add -A
  git commit -q -m "chore: bootstrap ${PROJECT_ID} from novel-template" || true
fi

echo "✓ 已创建 ${TARGET_DIR}"
echo ""
echo "下一步建议："
echo "  1. cd my-novels/${PROJECT_ID}"
echo "  2. 阅读模板根目录 docs/getting-started.md"
echo "  3. 让 AI 帮你填 bible/ 或参考 examples/short-story-001/ 手填"
