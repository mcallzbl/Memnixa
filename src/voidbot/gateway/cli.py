"""CLI and gateway entrypoints."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from voidbot.app import build_app
from voidbot.channels.manager import ChannelManager
from voidbot.config import (
    AppConfig,
    get_default_config_path,
    get_voidbot_home,
    load_config,
    sync_default_config,
)
from voidbot.gateway.client import GatewayClient
from voidbot.gateway.messages import InboundMessageContext
from voidbot.gateway.server import GatewayApplication, run_gateway_server
from voidbot.gateway.ui import render_single_turn, run_terminal_loop
from voidbot.session import SessionStore


def build_parser() -> argparse.ArgumentParser:
    """Build CLI parser."""
    parser = argparse.ArgumentParser(
        prog="voidbot",
        description="VoidBot CLI, gateway, config, and data tools",
    )
    _add_agent_arguments(parser)
    subparsers = parser.add_subparsers(dest="command", required=False)

    agent_parser = subparsers.add_parser(
        "agent",
        help="Run the agent locally or via gateway",
    )
    _add_agent_arguments(agent_parser)

    chat_parser = subparsers.add_parser(
        "chat",
        help="Backward-compatible alias of agent",
    )
    _add_agent_arguments(chat_parser)

    gateway_parser = subparsers.add_parser("gateway", help="Run the gateway server")
    gateway_parser.add_argument(
        "--config",
        type=Path,
        help=_config_help_text(),
    )
    gateway_parser.add_argument("--host", help="Gateway bind host")
    gateway_parser.add_argument("--port", type=int, help="Gateway bind port")

    config_parser = subparsers.add_parser(
        "config",
        help="Manage the user-level VoidBot config in ~/.voidbot",
    )
    config_subparsers = config_parser.add_subparsers(
        dest="config_command",
        required=True,
    )
    sync_parser = config_subparsers.add_parser(
        "sync",
        help="Create or incrementally update ~/.voidbot/config.json from the example template",
    )
    sync_parser.add_argument(
        "--path",
        action="store_true",
        help="Print the target config path after syncing",
    )
    config_subparsers.add_parser(
        "path",
        help="Print the default user-level config path",
    )
    config_subparsers.add_parser(
        "open",
        help="Open the default config file with the system default application",
    )

    data_parser = subparsers.add_parser(
        "data",
        help="Inspect the SQLite-backed stored sessions and messages",
    )
    data_subparsers = data_parser.add_subparsers(
        dest="data_command",
        required=True,
    )
    dump_parser = data_subparsers.add_parser(
        "dump",
        help="Print stored sessions and messages from the SQLite database",
    )
    dump_parser.add_argument(
        "--config",
        type=Path,
        help=_config_help_text(),
    )
    dump_parser.add_argument(
        "--session-id",
        help="Optional session id filter",
    )
    dump_parser.add_argument(
        "--limit",
        type=int,
        help="Limit the number of returned messages",
    )

    return parser


def main() -> None:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args()
    if args.command in {None, "agent", "chat"}:
        run_agent_command(
            config_path=args.config,
            first_message=args.message,
            via=args.via,
            gateway_url=args.gateway_url,
            gateway_host=args.gateway_host,
            gateway_port=args.gateway_port,
        )
        return
    if args.command == "gateway":
        run_gateway_command(
            config_path=args.config,
            host=args.host,
            port=args.port,
        )
        return
    if args.command == "config":
        if args.config_command == "sync":
            run_config_sync_command(show_path=args.path)
            return
        if args.config_command == "path":
            run_config_path_command()
            return
        if args.config_command == "open":
            run_config_open_command()
            return
    if args.command == "data" and args.data_command == "dump":
        run_data_dump_command(
            config_path=args.config,
            session_id=args.session_id,
            limit=args.limit,
        )


def _config_help_text() -> str:
    return (
        "Path to a JSON config file. "
        f"Default lookup: ./config.json, then {get_default_config_path()}"
    )


def _add_agent_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--config",
        type=Path,
        help=_config_help_text(),
    )
    parser.add_argument("--message", "-m", help="Send one message and exit")
    parser.add_argument(
        "--via",
        choices=("local", "gateway", "auto"),
        default=None,
        help="Choose how the CLI reaches the agent runtime.",
    )
    parser.add_argument(
        "--gateway-url",
        help="Gateway base URL, e.g. http://127.0.0.1:8787",
    )
    parser.add_argument("--gateway-host", help="Gateway host override")
    parser.add_argument("--gateway-port", type=int, help="Gateway port override")


def run_agent_command(
    config_path: Path | None,
    first_message: str | None,
    via: str | None,
    gateway_url: str | None,
    gateway_host: str | None,
    gateway_port: int | None,
) -> None:
    """Run the agent command in local, gateway, or auto mode."""
    local_config = _load_local_config_if_needed(config_path, via)
    effective_via = _resolve_cli_via(via, local_config)
    resolved_gateway_url = _resolve_gateway_url(
        config=local_config,
        explicit_url=gateway_url,
        explicit_host=gateway_host,
        explicit_port=gateway_port,
    )

    if first_message:
        result = _run_one_turn(
            message=first_message,
            via=effective_via,
            config=local_config,
            gateway_url=resolved_gateway_url,
        )
        render_single_turn(
            via=effective_via,
            config=local_config,
            gateway_url=resolved_gateway_url,
            user_message=first_message,
            result=result,
        )
        return

    run_terminal_loop(
        via=effective_via,
        config=local_config,
        gateway_url=resolved_gateway_url,
        execute=lambda user_message: _run_one_turn(
            message=user_message,
            via=effective_via,
            config=local_config,
            gateway_url=resolved_gateway_url,
        ),
    )


def run_gateway_command(
    config_path: Path | None,
    host: str | None,
    port: int | None,
) -> None:
    """Run the standalone gateway server."""
    config = load_config(config_path, require_api_key=True)
    app = build_app(config)
    channel_manager = ChannelManager(app.runtime, config.channels)
    bind_host = host or config.gateway_host
    bind_port = port or config.gateway_port
    run_gateway_server(
        application=GatewayApplication(
            runtime=app.runtime,
            channel_manager=channel_manager,
        ),
        host=bind_host,
        port=bind_port,
    )


def run_config_sync_command(*, show_path: bool) -> None:
    """Create or incrementally update the default user-level config."""
    config_path, created, added_paths = sync_default_config()
    verb = "created" if created else "updated"
    print(f"VoidBot config {verb}: {config_path}")
    if added_paths:
        print("Added missing fields:")
        for path in added_paths:
            print(f"  - {path}")
    else:
        print("No missing fields were added.")
    if show_path:
        print(f"VoidBot home: {get_voidbot_home()}")


def run_config_path_command() -> None:
    """Print the default user-level config path."""
    print(get_default_config_path())


def run_config_open_command() -> None:
    """Open the default config file."""
    config_path, _, _ = sync_default_config()
    _open_path(config_path)
    print(f"Opened {config_path}")


def run_data_dump_command(
    *,
    config_path: Path | None,
    session_id: str | None,
    limit: int | None,
) -> None:
    """Print stored SQLite data."""
    config = load_config(config_path, require_api_key=False)
    store = SessionStore(config.storage_path)
    payload = store.dump_data(session_id=session_id, limit=limit)
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def _open_path(path: Path) -> None:
    """Open a path with the platform default application."""
    if os.name == "nt":
        os.startfile(path)  # type: ignore[attr-defined]
        return
    if sys.platform == "darwin":
        subprocess.Popen(["/usr/bin/open", str(path)])
        return
    subprocess.Popen(["/usr/bin/xdg-open", str(path)])


def _run_one_turn(
    *,
    message: str,
    via: str,
    config: AppConfig | None,
    gateway_url: str | None,
) -> dict:
    inbound = InboundMessageContext(
        session_id="main",
        raw_body=message,
        body_for_agent=message.strip(),
    )
    if via == "local":
        return _run_local(inbound, config)
    if via == "gateway":
        return _run_via_gateway(inbound, gateway_url)
    try:
        return _run_via_gateway(inbound, gateway_url)
    except Exception as exc:
        if config is None:
            raise RuntimeError(
                f"gateway call failed and no local config is available for fallback: {exc}"
            ) from exc
        result = _run_local(inbound, config)
        result["meta"] = {"fallback": "local", "gateway_error": str(exc)}
        return result


def _run_local(inbound: InboundMessageContext, config: AppConfig | None) -> dict:
    if config is None:
        raise ValueError("local mode requires a config with provider credentials")
    app = build_app(config)
    result = app.runtime.run_turn(inbound)
    return {
        "ok": True,
        "mode": "local",
        "session_id": inbound.session_id,
        "run_id": inbound.run_id,
        "message_id": inbound.message_id,
        "reply": result.reply,
        "iterations": result.iterations,
        "tool_events": result.tool_events,
        "provider_id": result.provider_id,
        "provider_label": result.provider_label,
        "model_name": result.model_name,
    }


def _run_via_gateway(inbound: InboundMessageContext, gateway_url: str | None) -> dict:
    if not gateway_url:
        raise ValueError("gateway mode requires --gateway-url or gateway config")
    client = GatewayClient(gateway_url)
    response = client.run_agent(inbound)
    response["mode"] = "gateway"
    return response


def _load_local_config_if_needed(
    config_path: Path | None,
    via: str | None,
) -> AppConfig | None:
    if via == "gateway" and config_path is None:
        return None
    require_api_key = via != "gateway"
    return load_config(config_path, require_api_key=require_api_key)


def _resolve_cli_via(
    requested_via: str | None,
    config: AppConfig | None,
) -> str:
    via = requested_via or (config.cli_via if config else None) or "local"
    if via not in {"local", "gateway", "auto"}:
        raise ValueError(f"unsupported cli via mode: {via}")
    return via


def _resolve_gateway_url(
    *,
    config: AppConfig | None,
    explicit_url: str | None,
    explicit_host: str | None,
    explicit_port: int | None,
) -> str | None:
    if explicit_url:
        return explicit_url
    host = explicit_host or (config.gateway_host if config else None)
    port = explicit_port or (config.gateway_port if config else None)
    if explicit_host or explicit_port:
        if host and port:
            return f"http://{host}:{port}"
        return None
    if config and config.gateway_url:
        return config.gateway_url
    if host and port:
        return f"http://{host}:{port}"
    return None
