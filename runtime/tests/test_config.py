# 该文件由 Cursor 自动生成
"""config 模块单测。"""
from __future__ import annotations

from pathlib import Path

import pytest

from runtime.config import ALL_PROVIDERS, load_global_config, write_env_file
from runtime.errors import ConfigError


def test_load_global_config(template_root: Path) -> None:
    cfg = load_global_config(template_root=template_root)
    assert cfg.template_root == template_root
    for pid in ALL_PROVIDERS:
        assert pid in cfg.providers
    # 默认 deepseek（由 isolate_env fixture 注入 key）
    assert cfg.default_provider == "deepseek"
    assert cfg.providers["deepseek"].is_configured


def test_load_global_config_invalid_default(template_root: Path, monkeypatch) -> None:
    monkeypatch.setenv("NOVEL_DEFAULT_PROVIDER", "not-a-real-provider")
    with pytest.raises(ConfigError):
        load_global_config(template_root=template_root)


def test_write_env_file_preserves_comments(tmp_path: Path) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text(
        "# header comment\n"
        "EXISTING_KEY=old\n"
        "OTHER_KEY=keep\n"
        "# another comment\n",
        encoding="utf-8",
    )
    write_env_file(env_path, {"EXISTING_KEY": "new", "NEW_KEY": "added"})
    content = env_path.read_text(encoding="utf-8")
    assert "# header comment" in content
    assert "EXISTING_KEY=new" in content
    assert "EXISTING_KEY=old" not in content
    assert "OTHER_KEY=keep" in content
    assert "NEW_KEY=added" in content
