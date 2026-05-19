# 该文件由 Cursor 自动生成
"""配置加载。

负责：
- 加载 .env（仓库根目录）
- 解析 provider × tier × model 映射
- 解析 my-novels/<project>/project.json
- 给出路径锚点（templateRoot / projectRoot / specDir / schemasDir）

不修改任何文件；只读 + 解析。
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv

from .errors import ConfigError, ProjectNotFoundError, ProviderNotConfiguredError

ProviderId = Literal["openai", "anthropic", "deepseek", "qwen", "zhipu", "moonshot"]
Tier = Literal["small", "medium", "large"]

ALL_PROVIDERS: tuple[ProviderId, ...] = (
    "deepseek", "qwen", "zhipu", "moonshot", "openai", "anthropic",
)

# 与 .env.example 对齐的默认 base_url（如 .env 未指定）
DEFAULT_BASE_URLS: dict[ProviderId, str] = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com",
    "deepseek": "https://api.deepseek.com/v1",
    "qwen": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "zhipu": "https://open.bigmodel.cn/api/paas/v4",
    "moonshot": "https://api.moonshot.cn/v1",
}

# 与 .env.example 对齐的默认模型（如 .env 未指定）
DEFAULT_MODELS: dict[ProviderId, dict[Tier, str]] = {
    "openai": {
        "small": "gpt-4o-mini",
        "medium": "gpt-4o",
        "large": "gpt-4o",
    },
    "anthropic": {
        "small": "claude-haiku-4-5",
        "medium": "claude-sonnet-4-5",
        "large": "claude-opus-4-5",
    },
    "deepseek": {
        "small": "deepseek-chat",
        "medium": "deepseek-chat",
        "large": "deepseek-reasoner",
    },
    "qwen": {
        "small": "qwen-turbo",
        "medium": "qwen-plus",
        "large": "qwen-max",
    },
    "zhipu": {
        "small": "glm-4-flash",
        "medium": "glm-4-air",
        "large": "glm-4-plus",
    },
    "moonshot": {
        "small": "moonshot-v1-8k",
        "medium": "moonshot-v1-32k",
        "large": "moonshot-v1-128k",
    },
}

# 哪个 provider 走哪种协议
PROVIDER_PROTOCOL: dict[ProviderId, Literal["openai_compat", "anthropic"]] = {
    "openai": "openai_compat",
    "deepseek": "openai_compat",
    "qwen": "openai_compat",
    "zhipu": "openai_compat",
    "moonshot": "openai_compat",
    "anthropic": "anthropic",
}

# 哪些 provider 默认走系统代理（HTTP_PROXY / HTTPS_PROXY / ALL_PROXY）
# 境内 endpoint 默认不走代理，避免开了翻墙代理的用户因 SOCKS 之类问题报错。
# 用户可在 .env 用 <PROVIDER>_USE_PROXY=true/false 覆盖。
DEFAULT_USE_PROXY: dict[ProviderId, bool] = {
    "openai": True,
    "anthropic": True,
    "deepseek": False,
    "qwen": False,
    "zhipu": False,
    "moonshot": False,
}


# ─────────────────────────────────────────────────────────────


@dataclass
class ProviderConfig:
    """单个 provider 的连接配置。"""

    id: ProviderId
    api_key: str
    base_url: str
    models: dict[Tier, str]  # tier -> model id
    protocol: Literal["openai_compat", "anthropic"]
    use_proxy: bool = False  # 是否读取系统的 HTTP_PROXY / HTTPS_PROXY / ALL_PROXY

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)


@dataclass
class RuntimeOptions:
    """与 LLM 调用无关的运行时偏好。"""

    trace_enabled: bool = False
    hitl_mode: Literal["repl", "editor", "stop-resume"] = "repl"
    llm_timeout: int = 180
    llm_max_retries: int = 2


@dataclass
class GlobalConfig:
    """`.env` 解析结果 + 模板根路径。"""

    template_root: Path
    default_provider: ProviderId
    providers: dict[ProviderId, ProviderConfig]
    runtime: RuntimeOptions = field(default_factory=RuntimeOptions)

    @property
    def spec_dir(self) -> Path:
        return self.template_root / "spec"

    @property
    def schemas_dir(self) -> Path:
        return self.spec_dir / "schemas"

    @property
    def extensions_dir(self) -> Path:
        return self.template_root / "extensions"

    @property
    def my_novels_dir(self) -> Path:
        return self.template_root / "my-novels"

    @property
    def examples_dir(self) -> Path:
        return self.template_root / "examples"

    def get_configured_providers(self) -> list[ProviderConfig]:
        return [p for p in self.providers.values() if p.is_configured]

    def get_provider_or_raise(self, provider_id: ProviderId | None = None) -> ProviderConfig:
        pid = provider_id or self.default_provider
        p = self.providers[pid]
        if not p.is_configured:
            raise ProviderNotConfiguredError(
                f"Provider {pid} 未配置 API key。请检查 .env 中 {pid.upper()}_API_KEY 是否填写。"
            )
        return p


@dataclass
class ProjectConfig:
    """`my-novels/<id>/project.json` 解析结果。"""

    id: str
    title: str
    language: str
    project_root: Path
    raw: dict[str, Any]

    @property
    def spec_version(self) -> str:
        return self.raw.get("specVersion", "0.1.0")

    @property
    def length_category(self) -> str:
        return self.raw.get("lengthCategory", "short")

    @property
    def hitl_enabled(self) -> bool:
        return self.raw.get("hitl", {}).get("enabled", True)

    @property
    def hitl_granularity(self) -> str:
        return self.raw.get("hitl", {}).get("granularity", "chapter")

    @property
    def enabled_extensions(self) -> list[str]:
        return self.raw.get("enabledExtensions", [])

    @property
    def style_extension_ref(self) -> str | None:
        return self.raw.get("style")

    @property
    def runtime_options(self) -> dict[str, Any]:
        return self.raw.get("runtime", {})


# ─────────────────────────────────────────────────────────────


def _find_template_root(start: Path | None = None) -> Path:
    """从当前 cwd 向上找含 `spec/pipeline.md` + `pyproject.toml` 的目录。"""
    cwd = (start or Path.cwd()).resolve()
    for cand in [cwd, *cwd.parents]:
        if (cand / "spec" / "pipeline.md").exists() and (cand / "pyproject.toml").exists():
            return cand
    # 兜底：包安装位置的上两级
    return Path(__file__).resolve().parents[1]


def _read_env_str(key: str, default: str = "") -> str:
    return os.environ.get(key, default).strip()


def _read_env_bool(key: str, default: bool = False) -> bool:
    v = os.environ.get(key, "").strip().lower()
    if not v:
        return default
    return v in ("1", "true", "yes", "on")


def _read_env_int(key: str, default: int) -> int:
    v = os.environ.get(key, "").strip()
    if not v:
        return default
    try:
        return int(v)
    except ValueError:
        return default


def load_global_config(template_root: Path | None = None) -> GlobalConfig:
    """加载 .env + 模板根目录，构建 GlobalConfig。

    .env 是可选的；缺失时所有 provider 的 api_key 都是空。这种情况下
    用户必须显式传 provider_id 才能调用，否则 get_provider_or_raise 抛 ProviderNotConfiguredError。
    """
    root = (template_root or _find_template_root()).resolve()
    env_path = root / ".env"
    if env_path.exists():
        load_dotenv(env_path, override=False)

    default_provider_raw = _read_env_str("NOVEL_DEFAULT_PROVIDER", "deepseek").lower()
    if default_provider_raw not in ALL_PROVIDERS:
        raise ConfigError(
            f"NOVEL_DEFAULT_PROVIDER={default_provider_raw} 不在支持列表 {ALL_PROVIDERS} 中。"
        )
    default_provider: ProviderId = default_provider_raw  # type: ignore[assignment]

    providers: dict[ProviderId, ProviderConfig] = {}
    for pid in ALL_PROVIDERS:
        prefix = pid.upper()
        api_key = _read_env_str(f"{prefix}_API_KEY")
        base_url = _read_env_str(f"{prefix}_BASE_URL", DEFAULT_BASE_URLS[pid])
        models: dict[Tier, str] = {
            "small": _read_env_str(f"{prefix}_MODEL_SMALL", DEFAULT_MODELS[pid]["small"]),
            "medium": _read_env_str(f"{prefix}_MODEL_MEDIUM", DEFAULT_MODELS[pid]["medium"]),
            "large": _read_env_str(f"{prefix}_MODEL_LARGE", DEFAULT_MODELS[pid]["large"]),
        }
        use_proxy = _read_env_bool(f"{prefix}_USE_PROXY", DEFAULT_USE_PROXY[pid])
        providers[pid] = ProviderConfig(
            id=pid,
            api_key=api_key,
            base_url=base_url,
            models=models,
            protocol=PROVIDER_PROTOCOL[pid],
            use_proxy=use_proxy,
        )

    runtime_opts = RuntimeOptions(
        # Phase 2 起默认开 trace：审计 LLM 调用对调试章节写作 / AI 自检质量很关键
        trace_enabled=_read_env_bool("NOVEL_TRACE_ENABLED", True),
        hitl_mode=_read_env_str("NOVEL_HITL_MODE", "repl"),  # type: ignore[arg-type]
        llm_timeout=_read_env_int("NOVEL_LLM_TIMEOUT", 180),
        llm_max_retries=_read_env_int("NOVEL_LLM_MAX_RETRIES", 2),
    )

    return GlobalConfig(
        template_root=root,
        default_provider=default_provider,
        providers=providers,
        runtime=runtime_opts,
    )


def load_project(project_id: str, *, global_config: GlobalConfig | None = None) -> ProjectConfig:
    """加载 my-novels/<project_id>/project.json。"""
    gc = global_config or load_global_config()
    project_root = gc.my_novels_dir / project_id
    pj_path = project_root / "project.json"
    if not pj_path.exists():
        raise ProjectNotFoundError(
            f"找不到项目 {project_id}：缺 {pj_path}。请先用 `novel-cli new {project_id}` 创建。"
        )
    raw = json.loads(pj_path.read_text(encoding="utf-8"))
    return ProjectConfig(
        id=raw["id"],
        title=raw.get("title", project_id),
        language=raw.get("language", "zh-CN"),
        project_root=project_root,
        raw=raw,
    )


def write_env_file(path: Path, values: dict[str, str]) -> None:
    """把 values 写入 .env（保留注释；覆盖同名 key）。

    若 path 已存在，逐行解析：注释 / 空行原样保留；KEY=VAL 行如出现在
    values 中则被覆盖，否则原样保留。values 中存在但文件无此 key 的，
    追加到文件末尾。
    """
    existing_keys: set[str] = set()
    new_lines: list[str] = []

    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                new_lines.append(line)
                continue
            if "=" in stripped:
                key = stripped.split("=", 1)[0].strip()
                if key in values:
                    new_lines.append(f"{key}={values[key]}")
                    existing_keys.add(key)
                    continue
            new_lines.append(line)

    for k, v in values.items():
        if k not in existing_keys:
            new_lines.append(f"{k}={v}")

    path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
