"""Configuration loading."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class AppConfig:
    """Runtime configuration."""

    provider: str = "openai_chatgpt"
    api_key: str = ""
    api_base: str | None = None
    model: str | None = None
    workspace: Path = Path(".")
    session_file: Path = Path(".voidbot/session.jsonl")
    max_iterations: int = 8
    history_limit: int = 24
    system_prompt: str | None = None
    request_timeout: int = 120
    gateway_host: str = "127.0.0.1"
    gateway_port: int = 8787
    gateway_url: str | None = None
    cli_via: str = "local"

    @classmethod
    def from_mapping(cls, data: dict[str, Any]) -> "AppConfig":
        """Build config from a user mapping."""
        workspace = Path(data.get("workspace") or ".").expanduser().resolve()
        session_value = data.get("session_file") or ".voidbot/session.jsonl"
        session_file = Path(session_value).expanduser()
        if not session_file.is_absolute():
            session_file = workspace / session_file

        return cls(
            provider=str(data.get("provider") or "openai_chatgpt"),
            api_key=str(data.get("api_key") or ""),
            api_base=str(data["api_base"]) if data.get("api_base") else None,
            model=str(data["model"]) if data.get("model") else None,
            workspace=workspace,
            session_file=session_file.resolve(),
            max_iterations=int(data.get("max_iterations") or 8),
            history_limit=int(data.get("history_limit") or 24),
            system_prompt=str(data["system_prompt"])
            if data.get("system_prompt")
            else None,
            request_timeout=int(data.get("request_timeout") or 120),
            gateway_host=str(data.get("gateway_host") or "127.0.0.1"),
            gateway_port=int(data.get("gateway_port") or 8787),
            gateway_url=str(data["gateway_url"]) if data.get("gateway_url") else None,
            cli_via=str(data.get("cli_via") or "local"),
        )


def load_config(
    config_path: str | Path | None,
    *,
    require_api_key: bool = True,
) -> AppConfig:
    """Load config from JSON file and environment."""
    payload: dict[str, Any] = {}
    path: Path | None = None
    if config_path:
        path = Path(config_path).expanduser().resolve()
    else:
        default_path = Path("config.json")
        if default_path.exists():
            path = default_path.resolve()

    if path:
        payload = json.loads(path.read_text(encoding="utf-8"))

    env_map = {
        "provider": os.getenv("VOIDBOT_PROVIDER"),
        "api_key": os.getenv("VOIDBOT_API_KEY"),
        "api_base": os.getenv("VOIDBOT_API_BASE"),
        "model": os.getenv("VOIDBOT_MODEL"),
        "workspace": os.getenv("VOIDBOT_WORKSPACE"),
        "session_file": os.getenv("VOIDBOT_SESSION_FILE"),
        "max_iterations": os.getenv("VOIDBOT_MAX_ITERATIONS"),
        "history_limit": os.getenv("VOIDBOT_HISTORY_LIMIT"),
        "system_prompt": os.getenv("VOIDBOT_SYSTEM_PROMPT"),
        "request_timeout": os.getenv("VOIDBOT_REQUEST_TIMEOUT"),
        "gateway_host": os.getenv("VOIDBOT_GATEWAY_HOST"),
        "gateway_port": os.getenv("VOIDBOT_GATEWAY_PORT"),
        "gateway_url": os.getenv("VOIDBOT_GATEWAY_URL"),
        "cli_via": os.getenv("VOIDBOT_CLI_VIA"),
    }
    for key, value in env_map.items():
        if value not in (None, ""):
            payload[key] = value

    config = AppConfig.from_mapping(payload)
    if require_api_key and not config.api_key:
        raise ValueError(
            "api_key is required. Set it in config JSON or VOIDBOT_API_KEY."
        )
    return config
