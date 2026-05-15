"""一键跑所有测试。任何一项失败则退出码非 0。"""
from __future__ import annotations

import importlib
import sys
import traceback
from pathlib import Path

TESTS = [
    "test_schemas",
    "test_extensions",
    "test_cross_ref",
    "test_example",
]


def main() -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    overall_failed = 0
    for name in TESTS:
        print()
        print("=" * 72)
        print(f"  RUNNING  {name}")
        print("=" * 72)
        try:
            mod = importlib.import_module(name)
            failed = mod.run()  # 约定 run() 返回失败数
            if failed:
                overall_failed += failed
                print(f"  -> {name}: {failed} failures")
            else:
                print(f"  -> {name}: PASS")
        except Exception:
            overall_failed += 1
            print(f"  -> {name}: ERROR")
            traceback.print_exc()

    print()
    print("=" * 72)
    if overall_failed == 0:
        print("ALL TESTS PASSED")
        return 0
    print(f"FAILED: {overall_failed} item(s)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
