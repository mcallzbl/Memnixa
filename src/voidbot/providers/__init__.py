"""Provider helpers."""

from voidbot.config import AppConfig
from voidbot.providers.openai_compatible import OpenAICompatibleProvider
from voidbot.providers.registry import get_provider_spec


def build_provider(config: AppConfig) -> OpenAICompatibleProvider:
    """Build the configured provider."""
    spec = get_provider_spec(config.provider)
    return OpenAICompatibleProvider(
        spec=spec,
        api_key=config.api_key,
        api_base=config.api_base or spec.default_base_url,
        _model_name=config.model or spec.default_model,
        timeout=config.request_timeout,
    )
