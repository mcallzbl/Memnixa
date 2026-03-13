"""Single-session transcript storage."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(slots=True)
class SessionStore:
    """Append-only JSONL session storage."""

    path: Path

    def ensure_parent(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, message: dict[str, Any]) -> None:
        self.ensure_parent()
        record = {"timestamp": _utc_now(), **message}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    def load_history(self, limit: int = 24) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        rows: list[dict[str, Any]] = []
        with self.path.open("r", encoding="utf-8") as handle:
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
