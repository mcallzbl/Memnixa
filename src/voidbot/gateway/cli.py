"""CLI gateway."""

from __future__ import annotations

import argparse
from pathlib import Path

from voidbot.agent import AgentRuntime
from voidbot.config import load_config
from voidbot.context import ContextBuilder
from voidbot.gateway.messages import InboundMessageContext
from voidbot.providers import build_provider
from voidbot.session import SessionStore
from voidbot.tools import build_default_tool_registry


def build_parser() -> argparse.ArgumentParser:
    """Build CLI parser."""
    parser = argparse.ArgumentParser(prog="voidbot", description="VoidBot CLI gateway")
    subparsers = parser.add_subparsers(dest="command", required=True)

    chat_parser = subparsers.add_parser(
        "chat", help="Run the single-session chat gateway"
    )
    chat_parser.add_argument("--config", type=Path, help="Path to a JSON config file")
    chat_parser.add_argument("--message", "-m", help="Send one message and exit")
    return parser


def main() -> None:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args()
    if args.command == "chat":
        run_chat(config_path=args.config, first_message=args.message)


def run_chat(config_path: Path | None, first_message: str | None) -> None:
    """Run the chat gateway."""
    config = load_config(config_path)
    provider = build_provider(config)
    runtime = AgentRuntime(
        config=config,
        provider=provider,
        session=SessionStore(config.session_file),
        tools=build_default_tool_registry(config.workspace),
        context_builder=ContextBuilder(config),
    )

    if first_message:
        _run_one_turn(runtime, first_message)
        return

    print(
        f"VoidBot CLI gateway. Provider={config.provider} Model={provider.model_name}"
    )
    print("Type 'exit' or 'quit' to leave.")
    while True:
        try:
            user_message = input("You> ").strip()
        except EOFError:
            print()
            break
        if not user_message:
            continue
        if user_message.lower() in {"exit", "quit"}:
            break
        _run_one_turn(runtime, user_message)


def _run_one_turn(runtime: AgentRuntime, user_message: str) -> None:
    inbound = InboundMessageContext(
        session_id="main",
        raw_body=user_message,
        body_for_agent=user_message.strip(),
    )
    result = runtime.run_turn(inbound)
    print(
        f"[run] session={inbound.session_id} run_id={inbound.run_id} message_id={inbound.message_id}"
    )
    for event in result.tool_events:
        print(f"[tool] {event['tool_name']}({event['arguments']})")
        print(event["result"])
    print(f"VoidBot> {result.reply}")
