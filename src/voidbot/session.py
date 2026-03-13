"""SQLite-backed session storage."""

from __future__ import annotations

from contextlib import closing
import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import threading
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(slots=True)
class SessionState:
    """Stored session metadata."""

    session_id: str
    provider_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str | None = None
    updated_at: str | None = None


@dataclass(slots=True)
class SessionStore:
    """SQLite-backed chat history and session metadata."""

    path: Path
    _lock: threading.RLock = field(default_factory=threading.RLock)

    def __post_init__(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._lock:
            with closing(self._connect()) as connection:
                connection.execute("PRAGMA journal_mode=WAL")
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS sessions (
                        session_id TEXT PRIMARY KEY,
                        provider_id TEXT,
                        metadata_json TEXT NOT NULL DEFAULT '{}',
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )
                    """
                )
                connection.commit()
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS messages (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        session_id TEXT NOT NULL,
                        role TEXT NOT NULL,
                        content TEXT,
                        payload_json TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    )
                    """
                )

    def ensure_session(
        self,
        session_id: str,
        *,
        provider_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> SessionState:
        """Ensure a session row exists and return it."""
        now = _utc_now()
        with self._lock:
            with closing(self._connect()) as connection:
                connection.execute(
                    """
                    INSERT INTO sessions (session_id, provider_id, metadata_json, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(session_id) DO NOTHING
                    """,
                    (
                        session_id,
                        provider_id,
                        json.dumps(metadata or {}, ensure_ascii=False),
                        now,
                        now,
                    ),
                )
                connection.commit()
        return self.get_session_state(session_id) or SessionState(session_id=session_id)

    def get_session_state(self, session_id: str) -> SessionState | None:
        """Load one session state."""
        with self._lock:
            with closing(self._connect()) as connection:
                row = connection.execute(
                    """
                    SELECT session_id, provider_id, metadata_json, created_at, updated_at
                    FROM sessions
                    WHERE session_id = ?
                    """,
                    (session_id,),
                ).fetchone()
        if row is None:
            return None
        metadata = json.loads(row["metadata_json"] or "{}")
        if not isinstance(metadata, dict):
            metadata = {}
        return SessionState(
            session_id=str(row["session_id"]),
            provider_id=str(row["provider_id"]) if row["provider_id"] else None,
            metadata=metadata,
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    def update_session_state(
        self,
        session_id: str,
        *,
        provider_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> SessionState:
        """Merge and persist session metadata."""
        current = self.get_session_state(session_id)
        merged_metadata = dict(current.metadata if current else {})
        if metadata:
            merged_metadata.update(metadata)
        resolved_provider = (
            provider_id
            if provider_id is not None
            else (current.provider_id if current else None)
        )

        now = _utc_now()
        with self._lock:
            with closing(self._connect()) as connection:
                connection.execute(
                    """
                    INSERT INTO sessions (session_id, provider_id, metadata_json, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(session_id) DO UPDATE SET
                        provider_id = excluded.provider_id,
                        metadata_json = excluded.metadata_json,
                        updated_at = excluded.updated_at
                    """,
                    (
                        session_id,
                        resolved_provider,
                        json.dumps(merged_metadata, ensure_ascii=False),
                        current.created_at if current and current.created_at else now,
                        now,
                    ),
                )
                connection.commit()
        return self.get_session_state(session_id) or SessionState(session_id=session_id)

    def update_runtime_status(
        self,
        session_id: str,
        *,
        status: str,
        run_id: str | None = None,
        source_mode: str | None = None,
        channel: str | None = None,
    ) -> SessionState:
        """Persist the current runtime status for one session."""
        metadata = {
            "runtime_status": status,
            "runtime_status_updated_at": _utc_now(),
        }
        if run_id:
            metadata["active_run_id"] = run_id
        elif status != "replying":
            metadata["active_run_id"] = None
        if source_mode:
            metadata["source_mode"] = source_mode
        if channel:
            metadata["channel"] = channel
        return self.update_session_state(session_id, metadata=metadata)

    def append(self, message: dict[str, Any], *, session_id: str = "main") -> None:
        """Append one raw message payload."""
        self.ensure_session(session_id)
        payload = dict(message)
        content = payload.get("content")
        now = _utc_now()
        with self._lock:
            with closing(self._connect()) as connection:
                connection.execute(
                    """
                    INSERT INTO messages (session_id, role, content, payload_json, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        session_id,
                        str(payload.get("role") or "unknown"),
                        str(content) if content is not None else None,
                        json.dumps(payload, ensure_ascii=False),
                        now,
                    ),
                )
                connection.execute(
                    """
                    UPDATE sessions
                    SET updated_at = ?
                    WHERE session_id = ?
                    """,
                    (now, session_id),
                )
                connection.commit()

    def load_history(
        self,
        limit: int = 24,
        *,
        session_id: str = "main",
    ) -> list[dict[str, Any]]:
        """Load chat history for LLM input."""
        self.ensure_session(session_id)
        with self._lock:
            with closing(self._connect()) as connection:
                rows = connection.execute(
                    """
                    SELECT payload_json
                    FROM messages
                    WHERE session_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (session_id, limit),
                ).fetchall()
        parsed_rows = [json.loads(row["payload_json"]) for row in reversed(rows)]
        start_index = 0
        for index, row in enumerate(parsed_rows):
            if row.get("role") == "user":
                start_index = index
                break
        aligned = parsed_rows[start_index:]
        messages: list[dict[str, Any]] = []
        for row in aligned:
            message = self._to_llm_message(row)
            if message is not None:
                messages.append(message)
        return messages

    def list_sessions(self) -> list[dict[str, Any]]:
        """Return all sessions and metadata."""
        with self._lock:
            with closing(self._connect()) as connection:
                rows = connection.execute(
                    """
                    SELECT session_id, provider_id, metadata_json, created_at, updated_at
                    FROM sessions
                    ORDER BY updated_at DESC, session_id ASC
                    """
                ).fetchall()
        sessions: list[dict[str, Any]] = []
        for row in rows:
            metadata = json.loads(row["metadata_json"] or "{}")
            sessions.append(
                {
                    "session_id": row["session_id"],
                    "provider_id": row["provider_id"],
                    "metadata": metadata if isinstance(metadata, dict) else {},
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            )
        return sessions

    def list_messages(
        self,
        *,
        session_id: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """Return stored messages."""
        query = """
            SELECT id, session_id, role, content, payload_json, created_at
            FROM messages
        """
        params: list[Any] = []
        clauses: list[str] = []
        if session_id:
            clauses.append("session_id = ?")
            params.append(session_id)
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY id ASC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)

        with self._lock:
            with closing(self._connect()) as connection:
                rows = connection.execute(query, params).fetchall()

        messages: list[dict[str, Any]] = []
        for row in rows:
            payload = json.loads(row["payload_json"])
            messages.append(
                {
                    "id": row["id"],
                    "session_id": row["session_id"],
                    "role": row["role"],
                    "content": row["content"],
                    "payload": payload,
                    "created_at": row["created_at"],
                }
            )
        return messages

    def dump_data(
        self,
        *,
        session_id: str | None = None,
        limit: int | None = None,
    ) -> dict[str, Any]:
        """Return a JSON-serializable dump of stored data."""
        sessions = self.list_sessions()
        if session_id is not None:
            sessions = [item for item in sessions if item["session_id"] == session_id]
        return {
            "database_path": str(self.path),
            "sessions": sessions,
            "messages": self.list_messages(session_id=session_id, limit=limit),
        }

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
