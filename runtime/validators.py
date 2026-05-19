# 该文件由 Cursor 自动生成
"""JSON Schema 校验封装。

懒加载 spec/schemas/*.schema.json；解析 $ref（相对路径）通过 RefResolver 处理。
所有 Agent 在落盘前用 validate_against(payload, schema_name) 二次校验。
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, RefResolver

from .errors import LLMSchemaError


@lru_cache(maxsize=128)
def _load_schema_raw(schemas_dir: Path, schema_name: str) -> dict[str, Any]:
    p = schemas_dir / f"{schema_name}.schema.json"
    if not p.exists():
        raise FileNotFoundError(f"Schema 不存在：{p}")
    return json.loads(p.read_text(encoding="utf-8"))


def build_validator(schemas_dir: Path, schema_name: str) -> Draft202012Validator:
    """构造一个能解析同目录下 $ref 的 Draft 2020-12 Validator。"""
    schema = _load_schema_raw(schemas_dir, schema_name)
    base_uri = (schemas_dir.resolve().as_uri() + "/")
    # 把同目录所有 schema 预加载，便于 $ref 互引
    store: dict[str, dict[str, Any]] = {}
    for f in schemas_dir.glob("*.schema.json"):
        s = json.loads(f.read_text(encoding="utf-8"))
        store[base_uri + f.name] = s
        if "$id" in s:
            store[s["$id"]] = s
    resolver = RefResolver(base_uri=base_uri, referrer=schema, store=store)
    return Draft202012Validator(schema, resolver=resolver)


def validate_against(payload: dict[str, Any], schema_name: str, schemas_dir: Path) -> list[str]:
    """返回 error message 列表；空 = 通过。"""
    v = build_validator(schemas_dir, schema_name)
    errs: list[str] = []
    for e in v.iter_errors(payload):
        path = "/".join(str(x) for x in e.absolute_path) or "(root)"
        errs.append(f"{path}: {e.message}")
    return errs


def validate_or_raise(payload: dict[str, Any], schema_name: str, schemas_dir: Path) -> None:
    errs = validate_against(payload, schema_name, schemas_dir)
    if errs:
        raise LLMSchemaError(
            f"产物不符合 {schema_name}.schema.json：{len(errs)} 处问题。",
            validation_errors=errs,
        )


def parse_json_from_llm(content: str) -> dict[str, Any]:
    """从 LLM 输出中提取 JSON。

    支持：
    - 纯 JSON 文本
    - ```json ... ``` 围栏代码块
    - 其他文字包裹的 JSON 对象（取第一个完整对象）
    """
    text = content.strip()
    # 1) 围栏代码块
    if text.startswith("```"):
        # 去掉第一行 ```（含可能的语言标记）
        lines = text.splitlines()
        if lines:
            lines = lines[1:]
        # 去掉末尾 ```
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    # 2) 直接尝试 parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 3) 找第一个 { ... } 平衡块
    start = text.find("{")
    if start < 0:
        from .errors import LLMParseError
        raise LLMParseError("LLM 输出中找不到 JSON 对象。", raw={"content": content[:500]})
    depth = 0
    end = -1
    for i in range(start, len(text)):
        c = text[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    if end < 0:
        from .errors import LLMParseError
        raise LLMParseError("LLM 输出 JSON 不闭合。", raw={"content": content[:500]})

    snippet = text[start:end]
    try:
        return json.loads(snippet)
    except json.JSONDecodeError as e:
        from .errors import LLMParseError
        raise LLMParseError(f"LLM 输出 JSON 解析失败：{e}", raw={"content": snippet[:500]}) from e
