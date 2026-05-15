"""校验所有 JSON Schema 自身合法，并跑 fixtures/valid/* 与 fixtures/invalid/*。"""
from __future__ import annotations

from pathlib import Path

from jsonschema import Draft202012Validator

from utils import (
    SCHEMAS_DIR,
    build_validator,
    fail,
    load_json,
    ok,
    relpath,
    section,
    validate,
)

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def meta_validate_schemas() -> int:
    section("Schema 元校验（Draft 2020-12）")
    failed = 0
    for p in sorted(SCHEMAS_DIR.glob("*.schema.json")):
        try:
            schema = load_json(p)
            Draft202012Validator.check_schema(schema)
            ok(f"meta-schema OK: {relpath(p)}")
        except Exception as e:
            fail(f"meta-schema 失败: {relpath(p)} :: {e}")
            failed += 1
    return failed


def validate_fixture(name: str, kind: str) -> bool:
    """kind in ('valid','invalid')"""
    f = FIXTURES_DIR / kind / f"{name}.json"
    if not f.exists():
        return None  # 缺失 fixture
    instance = load_json(f)
    errors = validate(name, instance)
    if kind == "valid":
        if not errors:
            ok(f"valid 通过: {relpath(f)}")
            return True
        for e in errors:
            fail(f"valid 实例校验失败: {relpath(f)} :: {list(e.path)} :: {e.message}")
        return False
    else:
        if errors:
            ok(f"invalid 实例如预期被拒: {relpath(f)} ({len(errors)} errors)")
            return True
        fail(f"invalid 实例未被拒: {relpath(f)} —— 期望失败但通过了")
        return False


def run_fixtures() -> int:
    section("Fixtures (valid + invalid)")
    failed = 0
    seen = set()
    for kind in ("valid", "invalid"):
        kind_dir = FIXTURES_DIR / kind
        if not kind_dir.exists():
            continue
        for f in sorted(kind_dir.glob("*.json")):
            name = f.stem  # e.g. Project
            r = validate_fixture(name, kind)
            seen.add(name)
            if r is False:
                failed += 1
    # 报告未覆盖的 schema
    expected = {p.stem.replace(".schema", "") for p in SCHEMAS_DIR.glob("*.schema.json")}
    missing = sorted(expected - seen)
    if missing:
        print()
        print("  WARNING: 以下 schema 没有 fixture（建议补全）:")
        for m in missing:
            print(f"    - {m}")
    return failed


def run() -> int:
    failed = 0
    failed += meta_validate_schemas()
    failed += run_fixtures()
    return failed


if __name__ == "__main__":
    raise SystemExit(run())
