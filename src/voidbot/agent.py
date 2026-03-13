"""Agent runtime loop."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from voidbot.config import AppConfig
from voidbot.context import ContextBuilder
from voidbot.gateway.messages import InboundMessageContext
from voidbot.i18n import t
from voidbot.models import RunTurnResult
from voidbot.providers.manager import ProviderManager
from voidbot.runtime_env import detect_runtime_execution
from voidbot.session import SessionState, SessionStore
from voidbot.tools.base import ToolRegistry


@dataclass(slots=True)
class AgentRuntime:
    """Session-aware runtime."""

    config: AppConfig
    providers: ProviderManager
    session: SessionStore
    tools: ToolRegistry
    context_builder: ContextBuilder

    def run_turn(self, inbound: InboundMessageContext) -> RunTurnResult:
        """Run one user turn through the tool loop."""
        session_state = self.session.ensure_session(
            inbound.session_id,
            provider_id=self.config.default_provider,
        )
        session_state = self.session.update_session_state(
            inbound.session_id,
            provider_id=session_state.provider_id,
            metadata=self._build_session_metadata(inbound),
        )
        command_result = self._handle_control_command(inbound, session_state)
        if command_result is not None:
            return command_result

        active_provider_id = session_state.provider_id or self.config.default_provider
        provider_description = self.providers.describe(active_provider_id)
        history = self.session.load_history(
            limit=self.config.history_limit,
            session_id=inbound.session_id,
        )
        tool_summaries = self.tools.summaries()
        provider_summary = (
            f"{provider_description['id']} / "
            f"{provider_description['label']} / "
            f"{provider_description['model']}"
        )
        messages = self.context_builder.build_messages(
            history,
            inbound,
            tool_summaries,
            provider_summary,
        )
        provider = self.providers.build(active_provider_id)

        self.session.append(
            {
                "role": "user",
                "content": inbound.body_for_agent,
                "run_id": inbound.run_id,
                "message_id": inbound.message_id,
                "raw_body": inbound.raw_body,
                "session_id": inbound.session_id,
                "provider_id": active_provider_id,
            },
            session_id=inbound.session_id,
        )

        tool_events: list[dict] = []
        final_reply = "No reply produced."
        iteration = 0

        while iteration < self.config.max_iterations:
            iteration += 1
            response = provider.chat(messages=messages, tools=self.tools.schemas())

            assistant_message = {
                "role": "assistant",
                "content": response.content,
                "provider_id": active_provider_id,
                "model_name": provider.model_name,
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
                    "provider_id": active_provider_id,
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
            reply=final_reply,
            iterations=iteration,
            tool_events=tool_events,
            provider_id=provider_description["id"],
            provider_label=provider_description["label"],
            model_name=provider.model_name,
        )

    @staticmethod
    def _build_session_metadata(inbound: InboundMessageContext) -> dict[str, Any]:
        execution = detect_runtime_execution(
            entrypoint_path=inbound.entrypoint_path,
            python_executable=inbound.python_executable,
        )
        metadata: dict[str, Any] = {}
        for key, value in {
            "source_mode": inbound.source_mode,
            "channel": inbound.channel,
            "launch_cwd": inbound.launch_cwd,
            "entrypoint_path": inbound.entrypoint_path,
            "python_executable": inbound.python_executable,
            "runtime_mode": execution.runtime_mode,
            "install_mode": execution.install_mode,
        }.items():
            if value:
                metadata[key] = value
        if inbound.capabilities:
            metadata["channel_capabilities"] = list(inbound.capabilities)
        return metadata

    def _handle_control_command(
        self,
        inbound: InboundMessageContext,
        session_state: SessionState,
    ) -> RunTurnResult | None:
        """Handle built-in slash commands without calling the model."""
        text = inbound.body_for_agent.strip()
        if text == "/models":
            description = self._format_models(session_state.provider_id)
            self._record_control_command(
                inbound,
                command_text=text,
                reply_text=description,
                provider_id=session_state.provider_id or self.config.default_provider,
            )
            provider_description = self.providers.describe(session_state.provider_id)
            return RunTurnResult(
                reply=description,
                iterations=0,
                provider_id=provider_description["id"],
                provider_label=provider_description["label"],
                model_name=provider_description["model"],
            )

        if text == "/runtime":
            description = self._format_runtime(inbound)
            provider_description = self.providers.describe(session_state.provider_id)
            self._record_control_command(
                inbound,
                command_text=text,
                reply_text=description,
                provider_id=provider_description["id"],
            )
            return RunTurnResult(
                reply=description,
                iterations=0,
                provider_id=provider_description["id"],
                provider_label=provider_description["label"],
                model_name=provider_description["model"],
            )

        if text.startswith("/use "):
            provider_id = text.removeprefix("/use ").strip()
            if not provider_id:
                return None
            try:
                profile = self.providers.get_profile(provider_id)
            except ValueError as exc:
                provider_description = self.providers.describe(
                    session_state.provider_id
                )
                return RunTurnResult(
                    reply=str(exc),
                    iterations=0,
                    provider_id=provider_description["id"],
                    provider_label=provider_description["label"],
                    model_name=provider_description["model"],
                )
            state = self.session.update_session_state(
                inbound.session_id,
                provider_id=profile.id,
            )
            reply = t(
                "agent.use.switched",
                id=profile.id,
                label=profile.label or profile.preset,
                model=profile.model or "(default)",
            )
            self._record_control_command(
                inbound,
                command_text=text,
                reply_text=reply,
                provider_id=state.provider_id or profile.id,
            )
            provider_description = self.providers.describe(state.provider_id)
            return RunTurnResult(
                reply=reply,
                iterations=0,
                provider_id=provider_description["id"],
                provider_label=provider_description["label"],
                model_name=provider_description["model"],
            )

        return None

    def _record_control_command(
        self,
        inbound: InboundMessageContext,
        *,
        command_text: str,
        reply_text: str,
        provider_id: str,
    ) -> None:
        self.session.append(
            {
                "role": "command",
                "content": command_text,
                "run_id": inbound.run_id,
                "message_id": inbound.message_id,
                "provider_id": provider_id,
            },
            session_id=inbound.session_id,
        )
        self.session.append(
            {
                "role": "system",
                "content": reply_text,
                "run_id": inbound.run_id,
                "message_id": inbound.message_id,
                "provider_id": provider_id,
            },
            session_id=inbound.session_id,
        )

    def _format_models(self, active_provider_id: str | None) -> str:
        current_id = active_provider_id or self.config.default_provider
        lines = [t("agent.models.title")]
        for profile in self.providers.list_profiles():
            description = self.providers.describe(profile.id)
            marker = "*" if description["id"] == current_id else " "
            lines.append(
                f"{marker} {description['id']}. "
                f"{description['label']} "
                f"[preset={description['preset']}, model={description['model']}]"
            )
        lines.append(t("agent.models.switch_hint"))
        return "\n".join(lines)

    def _format_runtime(self, inbound: InboundMessageContext) -> str:
        execution = detect_runtime_execution(
            entrypoint_path=inbound.entrypoint_path,
            python_executable=inbound.python_executable,
        )
        lines = [t("agent.runtime.title")]
        lines.append(f"- runtime_mode: {execution.runtime_mode}")
        lines.append(f"- install_mode: {execution.install_mode}")
        lines.append(f"- source_mode: {inbound.source_mode or 'unknown'}")
        lines.append(f"- channel: {inbound.channel or 'unknown'}")
        lines.append(f"- launch_cwd: {inbound.launch_cwd or '(unknown)'}")
        lines.append(f"- entrypoint_path: {inbound.entrypoint_path or '(unknown)'}")
        lines.append(
            f"- python_executable: {inbound.python_executable or '(unknown)'}"
        )
        if execution.project_root:
            lines.append(f"- project_root: {execution.project_root}")
        lines.append(f"- package_root: {execution.package_root}")
        if execution.dist_info_path:
            lines.append(f"- dist_info_path: {execution.dist_info_path}")
        return "\n".join(lines)
