# Tests

本目录是 `novel-template` 自带的**静态校验测试**。它不验证 LLM 行为，只校验：

1. 所有 JSON Schema 文件本身合法（Draft 2020-12 meta-schema 校验）；
2. 模板提供的固定样例（`tests/fixtures/`）符合 / 故意违反对应 schema；
3. 所有扩展 `manifest.json` 符合 `extension-manifest.schema.json`；
4. 跨文件引用一致（agent 的 promptTemplate 文件存在、enabledExtensions 中的扩展存在、skills / rules 引用都能解析等）；
5. `examples/short-story-001/` 的每一份数据都通过对应 schema。

测试**只用 Python**，依赖 `pyyaml` + `jsonschema`。

## 运行

```bash
cd <仓库根>
python3 -m venv .venv
source .venv/bin/activate
pip install -r tests/requirements.txt
python tests/run_all.py
```

或者把单项跑起来：

```bash
python tests/test_schemas.py
python tests/test_extensions.py
python tests/test_cross_ref.py
python tests/test_example.py
```

## 目录

```
tests/
├─ README.md            （本文件）
├─ requirements.txt     （pyyaml + jsonschema）
├─ run_all.py           （一键跑所有 test_*.py，汇总通过 / 失败）
├─ utils.py             （共享的 schema 加载、引用解析工具）
├─ test_schemas.py      （JSON Schema 元校验 + fixtures valid/invalid）
├─ test_extensions.py   （manifest 校验）
├─ test_cross_ref.py    （跨文件引用一致性）
├─ test_example.py      （examples/short-story-001 全量校验）
└─ fixtures/
   ├─ valid/<SchemaName>.json
   └─ invalid/<SchemaName>.json
```

## 退出码

- `0`：全部通过
- `1`：任意一项失败

适合接入未来的 CI。

## 现行测试不覆盖的内容

- LLM 行为 / Agent 实际产物质量（需要真实编排器与 LLM 调用）；
- events.jsonl 重放后 hash 与 current.json.hash 的等价性（需要实现重放算法）；
- 性能与并发（属于编排器实现责任）。

这些将在未来的 SDK 包测试集中加入。
