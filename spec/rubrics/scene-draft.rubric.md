---
id: scene-draft
name: 场景草稿评分量表
stage: ai-validation
appliesTo: SceneDraft
passThreshold: 0.75
weights:
  目的达成: 0.20
  角色声音可信: 0.20
  冲突 / 节奏落实: 0.15
  事实一致性: 0.15
  视角与风格忠实: 0.15
  字数与节制: 0.05
  开场与收束: 0.10
---

# 场景草稿评分量表

每个场景草稿都按本量表评分。

## 维度说明

### 目的达成（0.20）

Beat.purpose 是否在正文中得到落实。

| 分段 | 说明 |
|---|---|
| 1.0 | Beat.purpose 完整呈现且自然 |
| 0.75 | 落实但偏弱 |
| 0.5 | 仅有暗示 |
| 0 | 与目的脱节 |

### 角色声音可信（0.20）

每位在场角色的言行是否符合其档案（含 modules.personality / speech / age）。

| 分段 | 说明 |
|---|---|
| 1.0 | 每位角色都"像自己"；无 OOC |
| 0.75 | 整体可信，1 处轻微违和 |
| 0.5 | 多角色趋同 |
| 0 | 明显 OOC |

### 冲突 / 节奏落实（0.15）

Beat.conflictHooks 与 expectedStateDeltas 是否被显式呈现。

| 分段 | 说明 |
|---|---|
| 1.0 | 全部呈现 |
| 0.5 | 部分呈现 |
| 0 | 大面积遗漏 |

### 事实一致性（0.15）

正文中事实点是否与 WorldSnapshot 一致。critical issue = 0 才可 ≥ 0.85。

### 视角与风格忠实（0.15）

视角统一、句长 / 对白比 / 修辞与 StyleProfile 一致。

### 字数与节制（0.05）

字数偏离 Beat.expectedWords ≤ 30% 才可 ≥ 0.85。

### 开场与收束（0.10）

是否有可识别的开场钩子与场景收尾。

## 触发 critical 的情形

- 出现违反任意硬规则（R-*）：相应维度 ≤ 0.5，overall 至多 0.7。
- 出现"凭空设定"（如新角色、新地点）：fact 维度直接 0。

## 输出格式

```jsonc
{
  "dimensions": {...},
  "overall": 0.83,
  "narrativeReason": "...",
  "criticalIssues": [...],
  "suggestionForRevision": "对 Reviser 的中文指引"
}
```
