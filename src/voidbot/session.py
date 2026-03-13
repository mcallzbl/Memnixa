"""Session transcript storage."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import re
import threading
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(slots=True)
class SessionStore:
    """Append-only JSONL session storage."""

    path: Path
    _lock: threading.RLock = field(default_factory=threading.RLock)

    def ensure_parent(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, message: dict[str, Any], *, session_id: str = "main") -> None:
        path = self.path_for(session_id)
        self.ensure_parent(path)
        record = {"timestamp": _utc_now(), **message}
        with self._lock:
            with path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    def load_history(
        self,
        limit: int = 24,
        *,
        session_id: str = "main",
    ) -> list[dict[str, Any]]:
        path = self.path_for(session_id)
        if not path.exists():
            return []
        rows: list[dict[str, Any]] = []
        with self._lock:
            with path.open("r", encoding="utf-8") as handle:
                for line in handle:
                    line = line.strip()
                    if not line:
                        continue
                    rows.append(json.loads(line))
        trimmed = rows[-limit:]
        start_index = 0
        for index, row in enumerate(trimmed):
            if row.get("role") == "user":
                start_index = index
                break
        aligned = trimmed[start_index:]
        messages: list[dict[str, Any]] = []
        for row in aligned:
            message = self._to_llm_message(row)
            if message is not None:
                messages.append(message)
        return messages

    def path_for(self, session_id: str = "main") -> Path:
        """Resolve the transcript file for a session."""
        if session_id == "main":
            return self.path

        suffix = self.path.suffix or ".jsonl"
        safe_session = re.sub(r"[^a-zA-Z0-9._-]+", "_", session_id).strip("_")
        safe_session = safe_session or "session"
        return self.path.parent / f"{self.path.stem}-{safe_session}{suffix}"

    @staticmethod
    def _to_llm_message(row: dict[str, Any]) -> dict[str, Any] | None:
        role = row.get("role")
        if role not in {"user", "assistant", "tool"}:
            return None

        message: dict[str, Any] = {"role": role, "content": row.get("content")}
        if role == "assistant" and row.get("tool_calls"):
            message["tool_calls"] = row["tool_calls"]
        if role == "tool":
            message["tool_call_id"] = row.get("tool_call_id")
            message["name"] = row.get("name")
        return message
