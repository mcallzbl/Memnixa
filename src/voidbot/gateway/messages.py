"""Gateway message shapes."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import uuid


def _new_id() -> str:
    return uuid.uuid4().hex


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(slots=True)
class InboundMessageContext:
    """Normalized gateway message."""

    session_id: str
    raw_body: str
    body_for_agent: str
    run_id: str | None = field(default_factory=_new_id)
    message_id: str | None = field(default_factory=_new_id)
    received_at: str | None = field(default_factory=_now_utc)
    source_mode: str = "unknown"
    channel: str | None = None
    launch_cwd: str | None = None
    entrypoint_path: str | None = None
    python_executable: str | None = None
    capabilities: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if not self.run_id:
            self.run_id = _new_id()
        if not self.message_id:
            self.message_id = _new_id()
        if not self.received_at:
            self.received_at = _now_utc()
        if not isinstance(self.capabilities, tuple):
            self.capabilities = tuple(str(item) for item in self.capabilities)
