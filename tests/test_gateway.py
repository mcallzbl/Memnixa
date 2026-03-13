from __future__ import annotations

import io
import unittest
from dataclasses import dataclass
from unittest.mock import patch

from voidbot.config import AppConfig
from voidbot.gateway.cli import _run_one_turn, build_parser, run_config_sync_command
from voidbot.gateway.messages import InboundMessageContext
from voidbot.gateway.server import GatewayApplication
from voidbot.models import RunTurnResult


@dataclass
class FakeRuntime:
    config: AppConfig

    def run_turn(self, inbound: InboundMessageContext) -> RunTurnResult:
        return RunTurnResult(
            reply=f"echo:{inbound.body_for_agent}",
            iterations=1,
            tool_events=[{"tool_name": "fake_tool", "arguments": {}, "result": "ok"}],
        )


class GatewayTests(unittest.TestCase):
    def test_gateway_application_executes_runtime(self) -> None:
        config = AppConfig(api_key="test-key")
        application = GatewayApplication(runtime=FakeRuntime(config=config))
        result = application.run_agent(
            {
                "session_id": "main",
                "run_id": "run-1",
                "message_id": "msg-1",
                "raw_body": "hello gateway",
                "body_for_agent": "hello gateway",
                "received_at": "2026-03-13T00:00:00+00:00",
            }
        )

        self.assertTrue(result["ok"])
        self.assertEqual(result["reply"], "echo:hello gateway")
        self.assertEqual(result["tool_events"][0]["tool_name"], "fake_tool")

    def test_gateway_mode_calls_gateway_client(self) -> None:
        with patch("voidbot.gateway.cli.GatewayClient.run_agent") as run_agent:
            run_agent.return_value = {
                "ok": True,
                "session_id": "main",
                "run_id": "run-1",
                "message_id": "msg-1",
                "reply": "echo:hello gateway",
                "iterations": 1,
                "tool_events": [],
            }
            result = _run_one_turn(
                message="hello gateway",
                via="gateway",
                config=None,
                gateway_url="http://127.0.0.1:8787",
            )

        self.assertTrue(result["ok"])
        self.assertEqual(result["mode"], "gateway")
        self.assertEqual(result["reply"], "echo:hello gateway")
        run_agent.assert_called_once()

    def test_auto_mode_falls_back_to_local(self) -> None:
        config = AppConfig(api_key="test-key")
        fake_app = type(
            "FakeApp",
            (),
            {"runtime": FakeRuntime(config=config)},
        )()
        with patch(
            "voidbot.gateway.cli._run_via_gateway",
            side_effect=RuntimeError("gateway down"),
        ):
            with patch("voidbot.gateway.cli.build_app", return_value=fake_app):
                result = _run_one_turn(
                    message="hello local",
                    via="auto",
                    config=config,
                    gateway_url="http://127.0.0.1:9999",
                )

        self.assertTrue(result["ok"])
        self.assertEqual(result["mode"], "local")
        self.assertEqual(result["reply"], "echo:hello local")
        self.assertEqual(result["meta"]["fallback"], "local")
        self.assertIn("gateway down", result["meta"]["gateway_error"])

    def test_cli_via_can_come_from_config(self) -> None:
        config = AppConfig(api_key="test-key", cli_via="gateway")
        with patch("voidbot.gateway.cli._run_via_gateway") as run_via_gateway:
            run_via_gateway.return_value = {
                "ok": True,
                "session_id": "main",
                "run_id": "run-1",
                "message_id": "msg-1",
                "reply": "echo:config gateway",
                "iterations": 1,
                "tool_events": [],
            }
            with patch("voidbot.gateway.cli.load_config", return_value=config):
                from voidbot.gateway.cli import run_agent_command

                run_agent_command(
                    config_path=None,
                    first_message="hello",
                    via=None,
                    gateway_url="http://127.0.0.1:8787",
                    gateway_host=None,
                    gateway_port=None,
                )

        run_via_gateway.assert_called_once()

    def test_config_sync_command_is_exposed_in_parser(self) -> None:
        parser = build_parser()
        args = parser.parse_args(["config", "sync"])

        self.assertEqual(args.command, "config")
        self.assertEqual(args.config_command, "sync")

    def test_config_sync_command_prints_added_fields(self) -> None:
        buffer = io.StringIO()
        with patch(
            "voidbot.gateway.cli.sync_default_config",
            return_value=(
                AppConfig().session_file.parent / "config.json",
                False,
                ["provider"],
            ),
        ):
            with patch("sys.stdout", buffer):
                run_config_sync_command(show_path=False)

        output = buffer.getvalue()
        self.assertIn("VoidBot config updated", output)
        self.assertIn("provider", output)


if __name__ == "__main__":
    unittest.main()
