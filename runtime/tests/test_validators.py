# 该文件由 Cursor 自动生成
"""validators.parse_json_from_llm 鲁棒性测试。"""
from __future__ import annotations

import pytest

from runtime.errors import LLMParseError
from runtime.validators import parse_json_from_llm


def test_pure_json():
    assert parse_json_from_llm('{"a": 1}') == {"a": 1}


def test_fenced_json():
    text = """```json
{"a": 1, "b": "中文"}
```"""
    assert parse_json_from_llm(text) == {"a": 1, "b": "中文"}


def test_fenced_without_lang():
    text = """```
{"a": 1}
```"""
    assert parse_json_from_llm(text) == {"a": 1}


def test_json_with_prefix_text():
    text = '好的，输出如下：\n{"a": 1, "b": 2}\n以上。'
    assert parse_json_from_llm(text) == {"a": 1, "b": 2}


def test_invalid_raises():
    with pytest.raises(LLMParseError):
        parse_json_from_llm("没有 JSON")
