"""Context assembly for model calls."""

from __future__ import annotations

import platform
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from voidbot.config import AppConfig
from voidbot.gateway.messages import InboundMessageContext


@dataclass(slots=True)
class ContextBuilder:
    """Build system prompt and request messages."""

    config: AppConfig

    def build_messages(
        self,
        history: list[dict],
        inbound: InboundMessageContext,
        tool_summaries: list[str],
        provider_summary: str,
    ) -> list[dict]:
        """Build a chat completion message array."""
        runtime_block = self._build_runtime_block(
            inbound,
            tool_summaries,
            provider_summary,
        )
        return [
            {"role": "system", "content": self._build_system_prompt()},
            *history,
            {
                "role": "user",
                "content": f"{runtime_block}\n\nUser Request:\n{inbound.body_for_agent}",
            },
        ]

    def _build_system_prompt(self) -> str:
        if self.config.system_prompt:
            return self.config.system_prompt
        return (
            "You are VoidBot, a practical coding agent.\n"
            "Use tools when needed.\n"
            "When a tool result is useful, reflect it in the final answer plainly.\n"
            "Do not invent tool results.\n"
            "Finish as soon as the task is completed."
        )

    def _build_runtime_block(
        self,
        inbound: InboundMessageContext,
        tool_summaries: list[str],
        provider_summary: str,
    ) -> str:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        tool_text = (
            "\n".join(f"- {item}" for item in tool_summaries) or "- no tools registered"
        )
        instructions = self._load_workspace_instructions(self.config.workspace)
        return (
            "[Runtime Context]\n"
            f"Time: {now}\n"
            f"Workspace: {self.config.workspace}\n"
            f"Platform: {platform.system()} {platform.machine()}\n"
            f"Session ID: {inbound.session_id}\n"
            f"Run ID: {inbound.run_id}\n"
            f"Message ID: {inbound.message_id}\n"
            f"Received At: {inbound.received_at}\n"
            f"Provider: {provider_summary}\n"
            "Available Tools:\n"
            f"{tool_text}\n\n"
            "Workspace Instructions:\n"
            f"{instructions}"
        )

    @staticmethod
    def _load_workspace_instructions(workspace: Path) -> str:
        for candidate in ("AGENTS.md", "CLAUDE.md", "SYSTEM.md"):
            path = workspace / candidate
            if path.exists():
                return path.read_text(encoding="utf-8").strip()
        return "(none)"
