"""Gateway message shapes."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(slots=True)
class InboundMessageContext:
    """Normalized gateway message."""

    session_id: str
    raw_body: str
    body_for_agent: str
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    message_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    received_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
