"""Agent runtime loop."""

from __future__ import annotations

from dataclasses import dataclass

from voidbot.config import AppConfig
from voidbot.context import ContextBuilder
from voidbot.gateway.messages import InboundMessageContext
from voidbot.models import RunTurnResult
from voidbot.providers.base import LLMProvider
from voidbot.session import SessionStore
from voidbot.tools.base import ToolRegistry


@dataclass(slots=True)
class AgentRuntime:
    """Single-session runtime."""

    config: AppConfig
    provider: LLMProvider
    session: SessionStore
    tools: ToolRegistry
    context_builder: ContextBuilder

    def run_turn(self, inbound: InboundMessageContext) -> RunTurnResult:
        """Run one user turn through the tool loop."""
        history = self.session.load_history(
            limit=self.config.history_limit,
            session_id=inbound.session_id,
        )
        tool_summaries = self.tools.summaries()
        messages = self.context_builder.build_messages(history, inbound, tool_summaries)

        self.session.append(
            {
                "role": "user",
                "content": inbound.body_for_agent,
                "run_id": inbound.run_id,
                "message_id": inbound.message_id,
                "raw_body": inbound.raw_body,
                "session_id": inbound.session_id,
            },
            session_id=inbound.session_id,
        )

        tool_events: list[dict] = []
        final_reply = "No reply produced."
        iteration = 0

        while iteration < self.config.max_iterations:
            iteration += 1
            response = self.provider.chat(messages=messages, tools=self.tools.schemas())

            assistant_message = {
                "role": "assistant",
                "content": response.content,
            }
            if response.has_tool_calls:
                assistant_message["tool_calls"] = [
                    tool_call.as_openai_payload() for tool_call in response.tool_calls
                ]
            messages.append(assistant_message)
            self.session.append(assistant_message, session_id=inbound.session_id)

            if not response.has_tool_calls:
                final_reply = response.content or final_reply
                break

            for tool_call in response.tool_calls:
                result = self.tools.execute(tool_call.name, tool_call.arguments)
                tool_event = {
                    "tool_name": tool_call.name,
                    "arguments": tool_call.arguments,
                    "result": result,
                    "run_id": inbound.run_id,
                }
                tool_events.append(tool_event)
                tool_message = {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "name": tool_call.name,
                    "run_id": inbound.run_id,
                    "content": self.tools.stringify_result(
                        tool_call.name,
                        tool_call.arguments,
                        result,
                    ),
                }
                messages.append(tool_message)
                self.session.append(tool_message, session_id=inbound.session_id)
        else:
            final_reply = (
                f"Stopped after reaching max_iterations={self.config.max_iterations}."
            )

        return RunTurnResult(
            reply=final_reply, iterations=iteration, tool_events=tool_events
        )
