"""Runtime environment helpers for prompt context."""

from __future__ import annotations

import os
from pathlib import Path
import platform
import shutil
import socket
import sys


def detect_host_name() -> str:
    """Return a stable host display name for prompt context."""
    for candidate in (platform.node(), socket.gethostname()):
        value = candidate.strip()
        if value:
            return value
    return "unknown"


def detect_shell_name() -> str | None:
    """Return the current shell name when it can be inferred."""
    if os.name == "nt":
        comspec = os.environ.get("COMSPEC", "").strip()
        if comspec:
            return Path(comspec).stem
        return "powershell"

    shell = os.environ.get("SHELL", "").strip()
    if shell:
        return Path(shell).name
    return None


def resolve_entrypoint_path(argv: list[str] | None = None) -> str | None:
    """Resolve the launched command path when available."""
    argv = argv or sys.argv
    if not argv:
        return None
    raw = (argv[0] or "").strip()
    if not raw:
        return None

    candidate = Path(raw).expanduser()
    if candidate.is_absolute() and candidate.exists():
        return str(candidate.resolve())

    if raw.startswith("."):
        relative = (Path.cwd() / candidate).resolve()
        if relative.exists():
            return str(relative)

    discovered = shutil.which(raw)
    if discovered:
        return str(Path(discovered).resolve())

    if candidate.exists():
        return str(candidate.resolve())
    return str(candidate)


def resolve_launch_cwd() -> str:
    """Return the current launch directory."""
    return str(Path.cwd().resolve())


def resolve_python_executable() -> str:
    """Return the active Python executable path."""
    return str(Path(sys.executable).resolve())
