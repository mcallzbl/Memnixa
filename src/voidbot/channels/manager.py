"""Channel manager that bridges chat platforms into the agent runtime."""

from __future__ import annotations

import asyncio
import logging
import threading
from typing import Any

from voidbot.agent import AgentRuntime
from voidbot.channels.base import BaseChannel, InboundChannelMessage
from voidbot.config import ChannelsConfig
from voidbot.gateway.messages import InboundMessageContext

LOGGER = logging.getLogger(__name__)


class ChannelManager:
    """Run enabled channels and route replies through the agent runtime."""

    def __init__(
        self,
        runtime: AgentRuntime,
        channels_config: ChannelsConfig,
        *,
        channel_factories: dict[str, type[BaseChannel]] | None = None,
    ) -> None:
        self.runtime = runtime
        self.channels_config = channels_config
        self.channel_factories = channel_factories or self._default_channel_factories()
        self.channels: dict[str, BaseChannel] = {}
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._started = threading.Event()
        self._channel_tasks: list[asyncio.Task[Any]] = []
        self._build_channels()

    def _default_channel_factories(self) -> dict[str, type[BaseChannel]]:
        from voidbot.channels.feishu import FeishuChannel
        from voidbot.channels.qq import QQChannel

        return {
            "feishu": FeishuChannel,
            "qq": QQChannel,
        }

    def _build_channels(self) -> None:
        specs = {
            "feishu": self.channels_config.feishu,
            "qq": self.channels_config.qq,
        }
        for name, config in specs.items():
            if not getattr(config, "enabled", False):
                continue
            factory = self.channel_factories.get(name)
            if factory is None:
                LOGGER.warning("Skipping unknown channel factory: %s", name)
                continue
            self.channels[name] = factory(config, self.handle_inbound)

    async def handle_inbound(self, message: InboundChannelMessage) -> None:
        """Run one inbound channel message through the agent and reply."""
        channel = self.channels.get(message.channel)
        if channel is None:
            LOGGER.warning("Received message for unknown channel: %s", message.channel)
            return

        inbound = InboundMessageContext(
            session_id=message.session_id,
            raw_body=message.raw_body or message.body,
            body_for_agent=message.body.strip(),
            run_id=message.run_id,
            message_id=message.message_id,
            received_at=message.received_at,
            source_mode="channel",
            channel=message.channel,
        )
        result = await asyncio.to_thread(self.runtime.run_turn, inbound)
        reply = result.reply.strip()
        if not reply:
            return

        await channel.send_text(
            message.reply_target,
            reply,
            reply_target_type=message.reply_target_type,
            metadata={
                "message_id": message.message_id,
                "iterations": result.iterations,
                "tool_events": result.tool_events,
                **message.metadata,
            },
        )

    def start_background(self) -> None:
        """Start channel listeners on a dedicated asyncio loop thread."""
        if not self.channels:
            return
        if self._thread and self._thread.is_alive():
            return

        self._started.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        self._started.wait(timeout=5)

    def _run_loop(self) -> None:
        loop = asyncio.new_event_loop()
        self._loop = loop
        asyncio.set_event_loop(loop)
        self._channel_tasks = [
            loop.create_task(channel.start(), name=f"channel:{name}")
            for name, channel in self.channels.items()
        ]
        self._started.set()
        try:
            loop.run_forever()
        finally:
            pending = [task for task in asyncio.all_tasks(loop) if not task.done()]
            for task in pending:
                task.cancel()
            if pending:
                loop.run_until_complete(
                    asyncio.gather(*pending, return_exceptions=True)
                )
            loop.close()
            self._loop = None

    async def _stop_async(self) -> None:
        for channel in self.channels.values():
            try:
                await channel.stop()
            except Exception:  # pragma: no cover
                LOGGER.exception("Failed to stop channel %s", channel.name)
        if self._channel_tasks:
            await asyncio.gather(*self._channel_tasks, return_exceptions=True)
        loop = asyncio.get_running_loop()
        loop.stop()

    def stop_background(self) -> None:
        """Stop all channel listeners."""
        if not self._loop:
            return
        future = asyncio.run_coroutine_threadsafe(self._stop_async(), self._loop)
        future.result(timeout=10)
        if self._thread:
            self._thread.join(timeout=10)
        self._thread = None
        self._started.clear()

    def get_status(self) -> dict[str, Any]:
        """Expose channel status for health checks."""
        return {
            name: {"enabled": True, "running": channel.is_running}
            for name, channel in self.channels.items()
        }
