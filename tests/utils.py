"""共享工具：加载 schema、解析跨文件引用、漂亮地打印结果。"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

REPO_ROOT = Path(__file__).resolve().parent.parent
SPEC_DIR = REPO_ROOT / "spec"
SCHEMAS_DIR = SPEC_DIR / "schemas"
EXTENSIONS_DIR = REPO_ROOT / "extensions"
EXAMPLE_DIR = REPO_ROOT / "examples" / "short-story-001"


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_jsonl(path: Path) -> list:
    out = []
    with path.open("r", encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise AssertionError(f"{path}: line {i} JSON 解析失败：{e}") from e
    return out


_SCHEMA_CACHE: dict[str, dict] = {}


def load_schema(name: str) -> dict:
    """按 ID 加载 spec/schemas/<name>.schema.json。"""
    if name in _SCHEMA_CACHE:
        return _SCHEMA_CACHE[name]
    path = SCHEMAS_DIR / f"{name}.schema.json"
    if not path.exists():
        raise FileNotFoundError(f"schema not found: {path}")
    data = load_json(path)
    _SCHEMA_CACHE[name] = data
    return data


def build_validator(schema_name: str) -> Draft202012Validator:
    """构造支持本地 $ref（同目录 schemas 互引用）的 Draft 2020-12 验证器。"""
    schema = load_schema(schema_name)
    base_uri = (SCHEMAS_DIR.resolve().as_uri()) + "/"
    try:
        # jsonschema >= 4.18：referencing API
        from referencing import Registry, Resource

        registry = Registry()
        for p in SCHEMAS_DIR.glob("*.schema.json"):
            doc = load_json(p)
            # 用相对名也注册一份，便于 $ref: "Goal.schema.json"
            registry = registry.with_resource(
                base_uri + p.name, Resource.from_contents(doc)
            )
            # 用 $id 注册一份
            sid = doc.get("$id")
            if sid:
                registry = registry.with_resource(sid, Resource.from_contents(doc))
        return Draft202012Validator(schema, registry=registry)
    except ImportError:
        # 退化：仍能跑大部分 schema，但 $ref 跨文件可能不解析
        return Draft202012Validator(schema)


def validate(schema_name: str, instance: Any) -> list[ValidationError]:
    v = build_validator(schema_name)
    # 用 base_uri 让相对 $ref 能解析
    return sorted(v.iter_errors(instance), key=lambda e: e.path)


def ok(msg: str) -> None:
    print(f"  \033[32mOK\033[0m  {msg}")


def fail(msg: str) -> None:
    print(f"  \033[31mFAIL\033[0m {msg}")


def section(title: str) -> None:
    print()
    print(f"== {title} ==")


def relpath(p: Path) -> str:
    try:
        return str(p.relative_to(REPO_ROOT))
    except ValueError:
        return str(p)
