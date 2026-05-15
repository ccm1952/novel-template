# my-novels/

本目录用于存放你**实际创作**的小说。每部小说都是一个**独立的 git 仓库**，与模板仓库解耦。

> 本目录及其子目录已被模板仓库的 `.gitignore` 屏蔽（仅保留本说明文件与 `.gitkeep`），所以你在这里 clone / init 的任何仓库不会被模板仓库追踪。

---

## 新建一部小说

### 方式 A：从零初始化

```bash
cd /Users/chen/Desktop/Dev/novel-template/my-novels
mkdir my-first-novel && cd my-first-novel
git init
# 然后按照 spec/project-layout.md 的目录结构创建子目录，并填写 project.json
```

### 方式 B：从公开示例复制后再独立化

```bash
cd /Users/chen/Desktop/Dev/novel-template/my-novels
cp -R ../examples/short-story-001 my-first-novel
cd my-first-novel
rm -rf .git           # 移除示例可能携带的历史
git init
# 修改 project.json 中的 id、title、enabledExtensions 等字段
```

### 方式 C：clone 一个已有的小说仓库

```bash
cd /Users/chen/Desktop/Dev/novel-template/my-novels
git clone <你的小说仓库 URL> my-first-novel
```

---

## 单部小说的标准目录结构

详见模板仓库的 [`spec/project-layout.md`](../spec/project-layout.md)。最小骨架如下：

```
my-first-novel/
├─ project.json          身份证：含 specVersion / enabledExtensions / 规则覆盖等
├─ README.md             该小说的简介（人工撰写）
├─ bible/                故事圣经（世界 / 人物 / 大纲 / 风格）
├─ chapters/             章节拆分结果
├─ beats/                场景级 beat sheet
├─ drafts/               未确认稿与人工审稿日志
├─ manuscript/           已 CONFIRMED 的权威成稿
├─ state/                事件源 + 世界快照
├─ qa/                   全文校验报告
└─ delivery/             最终交付资产
```

---

## 引用模板的方式

`project.json` 中可以通过相对路径或环境变量两种方式引用模板根：

```json
{
  "templateRoot": "../..",
  "specVersion": "0.1.0"
}
```

或在环境中设置 `NOVEL_TEMPLATE_ROOT=/Users/chen/Desktop/Dev/novel-template`，作为兜底解析路径。

---

## 与模板仓库的关系

- 模板仓库（`novel-template`）提供**规范与扩展定义**，所有小说共享读取。
- 单部小说仓库只存储**该小说的状态数据**，不修改模板。
- 当模板升级时，单部小说可按需迁移（详见 [`spec/persistence.md`](../spec/persistence.md) 中"版本迁移"章节）。
