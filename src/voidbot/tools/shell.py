"""Shell execution tool."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from voidbot.tools.base import Tool


class RunCommandTool(Tool):
    name = "run_command"
    description = (
        "Run a shell command inside the workspace and capture stdout and stderr."
    )
    parameters = {
        "type": "object",
        "properties": {
            "command": {"type": "string", "description": "Shell command to execute."},
            "timeout": {
                "type": "integer",
                "description": "Timeout in seconds.",
                "minimum": 1,
                "maximum": 600,
            },
        },
        "required": ["command"],
    }

    def __init__(self, workspace: Path):
        self.workspace = workspace

    def execute(self, arguments: dict[str, Any]) -> str:
        timeout = int(arguments.get("timeout") or 120)
        completed = subprocess.run(
            arguments["command"],
            cwd=self.workspace,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        stdout = completed.stdout.strip()
        stderr = completed.stderr.strip()
        return (
            f"exit_code: {completed.returncode}\n"
            f"stdout:\n{stdout or '(empty)'}\n"
            f"stderr:\n{stderr or '(empty)'}"
        )
