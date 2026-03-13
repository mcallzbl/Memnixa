"""Terminal UI helpers for the interactive CLI."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from prompt_toolkit import PromptSession
from prompt_toolkit.formatted_text import HTML
from prompt_toolkit.history import FileHistory
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.shortcuts import clear
from prompt_toolkit.styles import Style
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.rule import Rule
from rich.status import Status
from rich.table import Table
from rich.text import Text

from voidbot.config import AppConfig


PROMPT_STYLE = Style.from_dict(
    {
        "prompt": "bold #7aa2f7",
        "prompt.label": "bold #c0caf5",
        "prompt.border": "#7aa2f7",
        "bottom": "fg:#9aa5ce bg:#1a1b26",
    }
)


@dataclass(slots=True)
class TerminalUI:
    """Rich + prompt_toolkit based terminal interface."""

    via: str
    config: AppConfig | None
    gateway_url: str | None
    console: Console
    session: PromptSession

    @classmethod
    def create(
        cls,
        *,
        via: str,
        config: AppConfig | None,
        gateway_url: str | None,
    ) -> "TerminalUI":
        history_base = config.workspace if config else Path.cwd()
        history_path = history_base / ".voidbot" / "cli_history"
        history_path.parent.mkdir(parents=True, exist_ok=True)
        session = PromptSession(
            multiline=True,
            wrap_lines=True,
            history=FileHistory(str(history_path)),
            key_bindings=_build_key_bindings(),
            style=PROMPT_STYLE,
            reserve_space_for_menu=0,
        )
        return cls(
            via=via,
            config=config,
            gateway_url=gateway_url,
            console=Console(),
            session=session,
        )

    def print_welcome(self) -> None:
        """Render the CLI header."""
        self.console.print(
            Rule(
                title=(
                    "[bold #7aa2f7]VoidBot[/bold #7aa2f7] "
                    "[#9aa5ce]terminal agent[/#9aa5ce]"
                ),
                style="#414868",
            )
        )
        details = [
            f"mode={self.via}",
            f"provider={self.config.provider}"
            if self.config
            else "provider=(gateway-only)",
        ]
        if self.gateway_url:
            details.append(f"gateway={self.gateway_url}")
        self.console.print(
            Panel.fit(
                "\n".join(details)
                + "\nEnter submit, Esc+Enter newline, Ctrl+L clear screen",
                title="[bold #c0caf5]Session[/bold #c0caf5]",
                border_style="#7aa2f7",
                padding=(0, 1),
            )
        )

    def prompt(self) -> str:
        """Read one user message."""
        return self.session.prompt(
            HTML(
                "<prompt.border>┃</prompt.border> "
                "<prompt.label>主人</prompt.label> "
                "<prompt>输入消息</prompt>\n"
                "<prompt.border>╰─➤ </prompt.border>"
            ),
            bottom_toolbar=self._bottom_toolbar,
            prompt_continuation=lambda width, line_number, is_soft_wrap: (
                " " * (width - 3) + "│ "
            ),
        )

    def busy(self) -> Status:
        """Create the transient busy indicator."""
        spinner = "dots" if self.via != "gateway" else "line"
        label = (
            "VoidBot 正在思考与调用工具"
            if self.via != "gateway"
            else "VoidBot 正在等待 gateway 返回"
        )
        return self.console.status(f"[#9ece6a]{label}[/#9ece6a]", spinner=spinner)

    def render_turn(self, user_message: str, result: dict) -> None:
        """Render one full turn."""
        self.console.print()
        self.console.print(
            Panel(
                Text(user_message.strip() or "(empty)", style="#c0caf5"),
                title="[bold #f7768e]主人[/bold #f7768e]",
                border_style="#414868",
                padding=(0, 1),
            )
        )

        for index, event in enumerate(result.get("tool_events") or [], start=1):
            self.console.print(_render_tool_event(event, index))

        reply_text = str(result.get("reply") or "")
        self.console.print(
            Panel(
                Markdown(reply_text or "(no reply)"),
                title="[bold #7aa2f7]小月[/bold #7aa2f7]",
                subtitle=_build_reply_subtitle(result),
                subtitle_align="right",
                border_style="#7aa2f7",
                padding=(0, 1),
            )
        )

        meta = result.get("meta") or {}
        if meta.get("fallback") == "local":
            self.console.print(
                Text(
                    f"gateway 不可用，已回退本地执行: {meta.get('gateway_error')}",
                    style="#e0af68",
                )
            )

    def _bottom_toolbar(self) -> HTML:
        provider = self.config.provider if self.config else "gateway"
        model = self.config.model or "(default)" if self.config else "(remote)"
        gateway = self.gateway_url or "-"
        return HTML(
            "<bottom>"
            f" via {self.via} "
            f"• provider {provider} "
            f"• model {model} "
            f"• gateway {gateway} "
            "• exit quit/exit "
            "</bottom>"
        )


def run_terminal_loop(
    *,
    via: str,
    config: AppConfig | None,
    gateway_url: str | None,
    execute: Callable[[str], dict],
) -> None:
    """Run the interactive terminal loop."""
    ui = TerminalUI.create(via=via, config=config, gateway_url=gateway_url)
    ui.print_welcome()
    while True:
        try:
            user_message = ui.prompt().strip()
        except EOFError:
            ui.console.print()
            break
        except KeyboardInterrupt:
            ui.console.print(Text("输入已取消", style="#e0af68"))
            continue
        if not user_message:
            continue
        if user_message.lower() in {"exit", "quit"}:
            break
        with ui.busy():
            result = execute(user_message)
        ui.render_turn(user_message, result)


def render_single_turn(
    *,
    via: str,
    config: AppConfig | None,
    gateway_url: str | None,
    user_message: str,
    result: dict,
) -> None:
    """Render one non-interactive turn."""
    ui = TerminalUI.create(via=via, config=config, gateway_url=gateway_url)
    ui.render_turn(user_message, result)


def _build_key_bindings() -> KeyBindings:
    bindings = KeyBindings()

    @bindings.add("enter")
    def _(event) -> None:
        event.current_buffer.validate_and_handle()

    @bindings.add("escape", "enter")
    def _(event) -> None:
        event.current_buffer.insert_text("\n")

    @bindings.add("c-l")
    def _(event) -> None:
        clear()

    return bindings


def _render_tool_event(event: dict, index: int) -> Panel:
    arguments = str(event.get("arguments") or "{}")
    result = str(event.get("result") or "")
    if len(result) > 800:
        result = result[:800] + "\n...[truncated]"

    table = Table.grid(padding=(0, 1))
    table.add_row(Text("arguments", style="#9aa5ce"), Text(arguments, style="#c0caf5"))
    table.add_row(Text("result", style="#9aa5ce"), Text(result, style="#a9b1d6"))
    return Panel(
        table,
        title=f"[bold #9ece6a]tool #{index} · {event.get('tool_name')}[/bold #9ece6a]",
        border_style="#2ac3de",
        padding=(0, 1),
    )


def _build_reply_subtitle(result: dict) -> str:
    tool_count = len(result.get("tool_events") or [])
    return (
        f"mode={result.get('mode')} · iter={result.get('iterations')} · "
        f"tools={tool_count} · run={result.get('run_id')}"
    )
