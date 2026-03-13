"""Base gateway channel abstractions."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable
import uuid


def _new_id() -> str:
    return uuid.uuid4().hex


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(slots=True)
class InboundChannelMessage:
    """Normalized channel event."""

    channel: str
    chat_id: str
    sender_id: str
    body: str
    reply_target: str
    reply_target_type: str
    raw_body: str | None = None
    run_id: str = field(default_factory=_new_id)
    message_id: str = field(default_factory=_new_id)
    received_at: str = field(default_factory=_now_utc)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def session_id(self) -> str:
        return f"{self.channel}:{self.chat_id}"


InboundHandler = Callable[[InboundChannelMessage], Awaitable[None]]


class BaseChannel(ABC):
    """Abstract chat channel used by the standalone gateway."""

    name: str = "base"

    def __init__(self, config: Any, inbound_handler: InboundHandler) -> None:
        self.config = config
        self._inbound_handler = inbound_handler
        self._running = False

    @abstractmethod
    async def start(self) -> None:
        """Start listening for inbound messages."""

    @abstractmethod
    async def stop(self) -> None:
        """Stop the channel."""

    @abstractmethod
    async def send_text(
        self,
        reply_target: str,
        content: str,
        *,
        reply_target_type: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Send plain text back to the channel."""

    async def emit(self, message: InboundChannelMessage) -> None:
        """Forward an inbound channel message to the gateway runtime."""
        await self._inbound_handler(message)

    @property
    def is_running(self) -> bool:
        """Return whether the channel is active."""
        return self._running
