# 扩展加载器

编排器在 `open(projectRoot)` 时执行一次扩展加载，把 `extensions/`（全局）与 `<projectRoot>/extensions/`（Project 私有）下的 manifest 装配为一份**可调度的扩展索引**。

本文档规范扫描、解析、依赖排序、冲突检测的算法。

---

## 1. 输入

- 模板根目录 `<templateRoot>`：含 `extensions/<id>/manifest.json`（全局扩展）
- Project 根目录 `<projectRoot>`：可选含 `extensions/<id>/manifest.json`（Project 私有扩展）
- `<projectRoot>/project.json` 中的 `enabledExtensions`：`<id>@<semver-range>` 列表
- 当前模板的 `specVersion`（通常来自 `<templateRoot>/spec/version.txt` 或类似）

## 2. 装配步骤

```
1. scan()
2. validateEach()
3. resolveEnabled()
4. checkSpecVersion()
5. resolveConflicts()
6. topoSort()
7. groupByExtensionPoint()
8. freeze()
```

### 2.1 scan

```python
def scan(template_root, project_root):
    found = {}
    for path in [
        f"{template_root}/extensions/*/manifest.json",
        f"{project_root}/extensions/*/manifest.json",
    ]:
        for mp in glob(path):
            data = read_json(mp)
            data["_path"] = mp
            data["_scope"] = "project" if path.startswith(project_root) else "global"
            assert data["id"] not in found, f"duplicate extension id: {data['id']}"
            found[data["id"]] = data
    return found
```

注意：**同一 ID 不允许在 global 与 project 同时存在**。如需 override，project 应改用不同的 id（如 `ext.character.background.standard.local`）。

### 2.2 validateEach

每个 manifest 都用 `spec/extension-manifest.schema.json` 做 Draft 2020-12 校验；不通过则拒绝加载（不容忍）。

### 2.3 resolveEnabled

```python
def resolveEnabled(found, project):
    enabled = {}
    for entry in project.enabledExtensions:
        # entry 形如 "ext.character.base@^0.1.0"
        eid, range_ = parse_id_range(entry)
        if eid not in found:
            raise ExtensionNotFound(eid)
        ext = found[eid]
        if not semver_satisfies(ext.version, range_):
            raise ExtensionVersionMismatch(eid, ext.version, range_)
        enabled[eid] = ext
    return enabled
```

未被 enabledExtensions 显式启用的扩展**一律不加载**，即便它在 `extensions/` 下且 `enabled: true`。

### 2.4 checkSpecVersion

每个被启用扩展的 `specVersion` 必须满足当前模板的 spec 版本：

```python
def checkSpecVersion(enabled, current_spec_version):
    for ext in enabled.values():
        if not semver_satisfies(current_spec_version, ext.specVersion):
            raise SpecVersionMismatch(ext.id, ext.specVersion, current_spec_version)
```

### 2.5 resolveConflicts

```python
def resolveConflicts(enabled):
    for ext in enabled.values():
        for c in ext.get("conflictsWith", []):
            if c in enabled:
                raise ExtensionConflict(ext.id, c)
```

### 2.6 topoSort

按 `dependsOn` 做拓扑排序。若发现环，拒绝加载。

```python
def topoSort(enabled):
    graph = {eid: [d["id"] for d in ext.get("dependsOn", [])] for eid, ext in enabled.items()}
    # 检查依赖目标都在 enabled 内（且版本满足）
    for eid, deps in graph.items():
        for did in deps:
            if did not in enabled:
                raise MissingDependency(eid, did)
            depReq = next(d for d in enabled[eid].get("dependsOn", []) if d["id"] == did)
            if not semver_satisfies(enabled[did].version, depReq["version"]):
                raise DependencyVersionMismatch(eid, did, depReq["version"])
    return kahn_topo_sort(graph)  # 标准拓扑排序；同层按 ID 字典序
```

### 2.7 groupByExtensionPoint

把扩展按"挂载点"分组，便于运行时按 hook / agent / schema 查找：

```python
groups = {
  "agent_hooks": { "<agentId>": { "<hookName>": [ext, ext, ...] } },
  "agent_replaces": { "<agentId>": ext_or_None },
  "agent_wraps": { "<agentId>": { "before": [...], "after": [...], "around": [...] } },
  "skills": { "<skillId>": ext },
  "rules": { "<ruleId>": ext },
  "schema_patches": { "<schemaId>": [ext, ...] },
  "style_profiles": { "<styleProfileId>": ext },
  "stage_modules": { "<stageId>": [ext, ...] },
  "rubrics": { "<rubricId>": ext },
}
```

每个 hook 内的扩展按 priority 升序（相同 priority 按 ID 字典序）。

### 2.8 freeze

返回一个**只读**的 `ExtensionRegistry`，运行期不可再修改。任何对扩展的查询都走 Registry。

---

## 3. 同 hook 多扩展的 Reducer

当多个扩展挂载到同一 hook 且写同一字段时，按以下顺序决定最终值：

1. **不同命名空间 / 子命名空间** → 直接合并；
2. **同字段、不同值**：
   - 默认：**高 priority 覆盖低 priority**；
   - 若高 priority 扩展显式声明 `provides.reducer = "merge"`：递归合并对象；
   - 若高 priority 扩展显式声明 `provides.reducer = "weightedMean"`（仅数值字段）：加权平均（权重 = 各扩展的 priority）；
3. **数组字段**：默认拼接，去重保序；声明 `reducer = "replace"` 则覆盖；
4. **冲突追溯**：每次 reducer 行为都写入 trace，便于事后审计。

---

## 4. agent_replace 与 agent_wrap

- `agent_replace`：完全替换某 Agent 的执行体。一次只允许一个 agent_replace 命中同一 agentId；priority 必须 ≥ 100。多个 replace 同时命中 → 报 `ExtensionConflict`。
- `agent_wrap`：对原 Agent 做前 / 后 / 环绕处理。多个 wrap 可以并存，按 priority 升序排列后形成洋葱模型：

```
inputs ──► wrap1.before ──► wrap2.before ──► core ──► wrap2.after ──► wrap1.after ──► outputs
                                  │
                                  └── wrapAround 可在 core 处接管
```

---

## 5. 调试输出

加载器应支持一个调试函数：

```
dump(registry): {
  enabled: [{ id, version, scope, priority }],
  hooks: { "<agentId>:<hook>": ["<extId>", ...] },
  conflicts: [],
  warnings: [],
}
```

调用方在 CLI 或日志中可以打印这份 dump，便于排查"为什么这个扩展没生效"。

---

## 6. 性能要求

- 单次 `open()` 的扩展加载在中等仓库（≤ 200 个 manifest）下应 < 200ms（不含网络）；
- Registry 是不可变的，可在多 Project 间共享只读部分（global 扩展），但每个 Project 必须有独立的 `enabled` 视图（因为 enabledExtensions 不同）。
