"""Configuration loading."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


def get_voidbot_home() -> Path:
    """Return the user-level VoidBot home directory."""
    override = os.getenv("VOIDBOT_HOME")
    if override:
        return Path(override).expanduser().resolve()
    return (Path.home() / ".voidbot").resolve()


def get_default_config_path() -> Path:
    """Return the default config path in the user-level VoidBot home."""
    return get_voidbot_home() / "config.json"


def get_default_session_path() -> Path:
    """Return the default session transcript path."""
    return get_voidbot_home() / "session.jsonl"


def get_cli_history_path() -> Path:
    """Return the default CLI history file path."""
    return get_voidbot_home() / "cli_history"


def ensure_voidbot_home() -> Path:
    """Create the user-level VoidBot home if needed."""
    path = get_voidbot_home()
    path.mkdir(parents=True, exist_ok=True)
    return path


def build_example_config() -> dict[str, Any]:
    """Return the built-in example config template."""
    return {
        "provider": "zhipu_coding_plan",
        "api_key": "YOUR_API_KEY",
        "api_base": "https://open.bigmodel.cn/api/coding/paas/v4",
        "model": "glm-4.7",
        "workspace": ".",
        "session_file": "~/.voidbot/session.jsonl",
        "max_iterations": 8,
        "history_limit": 24,
        "system_prompt": (
            "You are VoidBot, a concise coding agent. "
            "Use tools when needed, cite tool results plainly, "
            "and finish once the task is complete."
        ),
        "gateway_host": "127.0.0.1",
        "gateway_port": 8787,
        "gateway_url": "http://127.0.0.1:8787",
        "cli_via": "local",
        "channels": {
            "feishu": {
                "enabled": False,
                "app_id": "YOUR_FEISHU_APP_ID",
                "app_secret": "YOUR_FEISHU_APP_SECRET",
                "group_policy": "mention",
            },
            "qq": {
                "enabled": False,
                "app_id": "YOUR_QQ_APP_ID",
                "secret": "YOUR_QQ_SECRET",
            },
        },
    }


def merge_missing_fields(
    current: dict[str, Any],
    example: dict[str, Any],
) -> tuple[dict[str, Any], list[str]]:
    """Merge missing keys from *example* into *current* recursively."""
    merged = dict(current)
    added_paths: list[str] = []

    for key, example_value in example.items():
        if key not in merged:
            merged[key] = example_value
            added_paths.append(key)
            continue

        current_value = merged[key]
        if isinstance(current_value, dict) and isinstance(example_value, dict):
            nested, nested_paths = merge_missing_fields(current_value, example_value)
            merged[key] = nested
            added_paths.extend([f"{key}.{path}" for path in nested_paths])

    return merged, added_paths


def sync_default_config() -> tuple[Path, bool, list[str]]:
    """Create or incrementally update the user-level config file."""
    ensure_voidbot_home()
    config_path = get_default_config_path()
    example = build_example_config()
    created = not config_path.exists()

    current: dict[str, Any] = {}
    if config_path.exists():
        loaded = json.loads(config_path.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise ValueError("default config must be a JSON object")
        current = loaded

    merged, added_paths = merge_missing_fields(current, example)
    config_path.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return config_path, created, added_paths


@dataclass(slots=True)
class FeishuChannelConfig:
    """Feishu channel configuration."""

    enabled: bool = False
    app_id: str = ""
    app_secret: str = ""
    encrypt_key: str | None = None
    verification_token: str | None = None
    group_policy: str = "mention"

    @classmethod
    def from_mapping(cls, data: dict[str, Any] | None) -> "FeishuChannelConfig":
        payload = data or {}
        return cls(
            enabled=bool(payload.get("enabled", False)),
            app_id=str(payload.get("app_id") or ""),
            app_secret=str(payload.get("app_secret") or ""),
            encrypt_key=str(payload["encrypt_key"])
            if payload.get("encrypt_key")
            else None,
            verification_token=str(payload["verification_token"])
            if payload.get("verification_token")
            else None,
            group_policy=str(payload.get("group_policy") or "mention"),
        )


@dataclass(slots=True)
class QQChannelConfig:
    """QQ channel configuration."""

    enabled: bool = False
    app_id: str = ""
    secret: str = ""

    @classmethod
    def from_mapping(cls, data: dict[str, Any] | None) -> "QQChannelConfig":
        payload = data or {}
        return cls(
            enabled=bool(payload.get("enabled", False)),
            app_id=str(payload.get("app_id") or ""),
            secret=str(payload.get("secret") or ""),
        )


@dataclass(slots=True)
class ChannelsConfig:
    """Gateway channel settings."""

    feishu: FeishuChannelConfig = field(default_factory=FeishuChannelConfig)
    qq: QQChannelConfig = field(default_factory=QQChannelConfig)

    @classmethod
    def from_mapping(cls, data: dict[str, Any] | None) -> "ChannelsConfig":
        payload = data or {}
        return cls(
            feishu=FeishuChannelConfig.from_mapping(payload.get("feishu")),
            qq=QQChannelConfig.from_mapping(payload.get("qq")),
        )


@dataclass(slots=True)
class AppConfig:
    """Runtime configuration."""

    provider: str = "openai_chatgpt"
    api_key: str = ""
    api_base: str | None = None
    model: str | None = None
    workspace: Path = Path(".")
    session_file: Path = field(default_factory=get_default_session_path)
    max_iterations: int = 8
    history_limit: int = 24
    system_prompt: str | None = None
    request_timeout: int = 120
    gateway_host: str = "127.0.0.1"
    gateway_port: int = 8787
    gateway_url: str | None = None
    cli_via: str = "local"
    channels: ChannelsConfig = field(default_factory=ChannelsConfig)

    @classmethod
    def from_mapping(cls, data: dict[str, Any]) -> "AppConfig":
        """Build config from a user mapping."""
        workspace = Path(data.get("workspace") or ".").expanduser().resolve()
        session_value = data.get("session_file") or str(get_default_session_path())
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
            channels=ChannelsConfig.from_mapping(data.get("channels")),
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
        current_dir_path = Path("config.json")
        user_home_path = get_default_config_path()
        if current_dir_path.exists():
            path = current_dir_path.resolve()
        elif user_home_path.exists():
            path = user_home_path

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
