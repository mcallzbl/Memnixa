from __future__ import annotations

import asyncio
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path

from voidbot.channels.base import BaseChannel, InboundChannelMessage
from voidbot.channels.manager import ChannelManager
from voidbot.config import AppConfig
from voidbot.models import RunTurnResult


@dataclass
class FakeRuntime:
    config: AppConfig

    def __post_init__(self) -> None:
        self.calls: list[str] = []

    def run_turn(self, inbound) -> RunTurnResult:
        self.calls.append(inbound.session_id)
        return RunTurnResult(reply=f"echo:{inbound.body_for_agent}", iterations=1)


class FakeChannel(BaseChannel):
    name = "feishu"

    def __init__(self, config, inbound_handler) -> None:
        super().__init__(config, inbound_handler)
        self.sent: list[dict] = []

    async def start(self) -> None:
        self._running = True
        while self._running:
            await asyncio.sleep(0.1)

    async def stop(self) -> None:
        self._running = False

    async def send_text(
        self,
        reply_target: str,
        content: str,
        *,
        reply_target_type: str,
        metadata: dict | None = None,
    ) -> None:
        self.sent.append(
            {
                "reply_target": reply_target,
                "reply_target_type": reply_target_type,
                "content": content,
                "metadata": metadata or {},
            }
        )


class ChannelManagerTests(unittest.TestCase):
    def test_channel_message_routes_through_runtime_and_back(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config = AppConfig.from_mapping(
                {
                    "default_provider": "1",
                    "providers": [
                        {
                            "id": "1",
                            "preset": "openai_chatgpt",
                            "api_key": "test-key",
                        }
                    ],
                    "workspace": temp_dir,
                    "database_path": str(Path(temp_dir) / ".voidbot/voidbot.db"),
                    "channels": {
                        "feishu": {
                            "enabled": True,
                            "app_id": "app-id",
                            "app_secret": "secret",
                        }
                    },
                }
            )
            runtime = FakeRuntime(config=config)
            manager = ChannelManager(
                runtime,
                config.channels,
                channel_factories={"feishu": FakeChannel},
            )
            message = InboundChannelMessage(
                channel="feishu",
                chat_id="oc_demo",
                sender_id="ou_demo",
                body="hello",
                reply_target="oc_demo",
                reply_target_type="chat_id",
                message_id="msg-1",
            )

            asyncio.run(manager.handle_inbound(message))

        self.assertEqual(runtime.calls, ["feishu:oc_demo"])
        channel = manager.channels["feishu"]
        self.assertEqual(channel.sent[0]["content"], "echo:hello")
        self.assertEqual(channel.sent[0]["reply_target"], "oc_demo")
