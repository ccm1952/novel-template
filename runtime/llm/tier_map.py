# 该文件由 Cursor 自动生成
"""把 (provider, tier) 解析为 (provider_config, model_id)。

支持的 override 顺序（高优先级在前）：
1. project.json.llm.tiers.<tier>.purpose 包含 purpose 时 → 用 tier 对应 provider
2. project.json.llm.providerByPurpose.<purpose> 显式指定 provider（可选扩展）
3. .env 的 NOVEL_DEFAULT_PROVIDER

注意：spec 0.1.x 里 project.json.llm.tiers.<tier>.purpose 是「该 tier 适用于哪些 purpose」，
但**不强制**指定 provider；MVP 实现里默认 tier 与 provider 解耦：
- provider 由 default_provider 决定（除非 project.json.llm.providerByPurpose 覆盖）
- tier → model 由该 provider 的 small/medium/large 决定

未来若要让不同 tier 走不同 provider，需要扩展 project.json schema。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..config import GlobalConfig, ProviderConfig, ProviderId, Tier
from ..errors import ProviderNotConfiguredError


@dataclass
class ResolvedTarget:
    """一次 LLM 调用解析后的目标。"""

    provider: ProviderConfig
    model: str


def resolve_tier(
    global_config: GlobalConfig,
    *,
    tier: Tier,
    purpose: str,
    project_llm: dict[str, Any] | None = None,
) -> ResolvedTarget:
    """决定本次调用打给哪个 provider 的哪个 model。"""
    project_llm = project_llm or {}

    # 1) 显式 provider 覆盖（高级用法；project.json.llm.providerByPurpose 是本 runtime 引入的扩展字段）
    provider_id: ProviderId | None = None
    p_by_purpose = project_llm.get("providerByPurpose", {})
    if purpose in p_by_purpose and p_by_purpose[purpose] in global_config.providers:
        provider_id = p_by_purpose[purpose]

    # 2) project.json.llm.providerByTier.<tier>
    if provider_id is None:
        p_by_tier = project_llm.get("providerByTier", {})
        if tier in p_by_tier and p_by_tier[tier] in global_config.providers:
            provider_id = p_by_tier[tier]

    # 3) 全局 default
    if provider_id is None:
        provider_id = global_config.default_provider

    provider = global_config.providers[provider_id]
    if not provider.is_configured:
        # 找一个 configured 的同等优先 provider 回落
        for fallback in global_config.get_configured_providers():
            provider = fallback
            provider_id = fallback.id
            break
        else:
            raise ProviderNotConfiguredError(
                "找不到任何已配置的 provider（请在 .env 至少填一个 *_API_KEY）。"
            )

    # 4) model 由 (provider, tier) 决定，允许 project.json.llm.tiers.<tier>.model 覆盖
    tier_cfg = project_llm.get("tiers", {}).get(tier, {})
    model = tier_cfg.get("model") or provider.models[tier]

    return ResolvedTarget(provider=provider, model=model)
