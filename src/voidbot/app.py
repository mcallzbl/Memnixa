"""Shared application builders."""

from __future__ import annotations

from dataclasses import dataclass

from voidbot.agent import AgentRuntime
from voidbot.config import AppConfig
from voidbot.context import ContextBuilder
from voidbot.providers import ProviderManager
from voidbot.session import SessionStore
from voidbot.tools import build_default_tool_registry


@dataclass(slots=True)
class VoidBotApp:
    """Resolved application dependencies."""

    config: AppConfig
    runtime: AgentRuntime


def build_app(config: AppConfig) -> VoidBotApp:
    """Build a runtime app from config."""
    runtime = AgentRuntime(
        config=config,
        providers=ProviderManager(config),
        session=SessionStore(config.storage_path),
        tools=build_default_tool_registry(
            config.workspace,
            jina_api_key=config.jina_api_key,
            request_timeout=config.request_timeout,
        ),
        context_builder=ContextBuilder(config),
    )
    return VoidBotApp(config=config, runtime=runtime)
