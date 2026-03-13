"""Shared application builders."""

from __future__ import annotations

from dataclasses import dataclass

from voidbot.agent import AgentRuntime
from voidbot.config import AppConfig
from voidbot.context import ContextBuilder
from voidbot.providers import build_provider
from voidbot.session import SessionStore
from voidbot.tools import build_default_tool_registry


@dataclass(slots=True)
class VoidBotApp:
    """Resolved application dependencies."""

    config: AppConfig
    runtime: AgentRuntime


def build_app(config: AppConfig) -> VoidBotApp:
    """Build a runtime app from config."""
    provider = build_provider(config)
    runtime = AgentRuntime(
        config=config,
        provider=provider,
        session=SessionStore(config.session_file),
        tools=build_default_tool_registry(config.workspace),
        context_builder=ContextBuilder(config),
    )
    return VoidBotApp(config=config, runtime=runtime)
