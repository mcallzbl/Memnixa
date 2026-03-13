"""Provider helpers."""

from voidbot.config import ProviderConfig
from voidbot.providers.openai_compatible import OpenAICompatibleProvider
from voidbot.providers.manager import ProviderManager
from voidbot.providers.registry import get_provider_spec


def build_provider(
    profile: ProviderConfig, *, timeout: int = 120
) -> OpenAICompatibleProvider:
    """Build one configured provider client."""
    spec = get_provider_spec(profile.preset)
    return OpenAICompatibleProvider(
        spec=spec,
        api_key=profile.api_key,
        api_base=profile.api_base or spec.default_base_url,
        _model_name=profile.model or spec.default_model,
        timeout=timeout,
    )


__all__ = ["ProviderManager", "build_provider"]
