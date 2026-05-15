"""校验所有 extensions/*/manifest.json 符合 spec/extension-manifest.schema.json。"""
from __future__ import annotations

from pathlib import Path

from jsonschema import Draft202012Validator

from utils import (
    EXTENSIONS_DIR,
    SPEC_DIR,
    fail,
    load_json,
    ok,
    relpath,
    section,
)


def run() -> int:
    section("Extension manifests 校验")
    schema_path = SPEC_DIR / "extension-manifest.schema.json"
    if not schema_path.exists():
        fail(f"未找到 extension-manifest.schema.json")
        return 1
    schema = load_json(schema_path)
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)

    failed = 0
    found = 0
    for m in sorted(EXTENSIONS_DIR.glob("*/manifest.json")):
        found += 1
        instance = load_json(m)
        errors = sorted(validator.iter_errors(instance), key=lambda e: e.path)
        if not errors:
            ok(f"{relpath(m)} ({instance.get('id')}@{instance.get('version')})")
        else:
            failed += 1
            for e in errors:
                fail(f"{relpath(m)} :: {list(e.path)} :: {e.message}")
    if found == 0:
        fail("没有发现任何 extension manifest")
        failed += 1
    return failed


if __name__ == "__main__":
    raise SystemExit(run())
