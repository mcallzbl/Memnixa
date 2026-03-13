"""Filesystem tools."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from voidbot.tools.base import Tool


class ListDirTool(Tool):
    name = "list_dir"
    description = "List files and directories under a relative path."
    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Relative path inside the workspace.",
            },
        },
    }

    def __init__(self, workspace: Path):
        self.workspace = workspace

    def execute(self, arguments: dict[str, Any]) -> str:
        target = _resolve_workspace_path(
            self.workspace, str(arguments.get("path") or ".")
        )
        if not target.exists():
            return f"{target} does not exist."
        rows = []
        for child in sorted(target.iterdir(), key=lambda item: item.name):
            suffix = "/" if child.is_dir() else ""
            rows.append(f"{child.relative_to(self.workspace)}{suffix}")
        return "\n".join(rows) or "(empty directory)"


class ReadFileTool(Tool):
    name = "read_file"
    description = "Read a UTF-8 text file inside the workspace."
    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Relative path inside the workspace.",
            },
        },
        "required": ["path"],
    }

    def __init__(self, workspace: Path):
        self.workspace = workspace

    def execute(self, arguments: dict[str, Any]) -> str:
        target = _resolve_workspace_path(self.workspace, str(arguments["path"]))
        return target.read_text(encoding="utf-8")


class WriteFileTool(Tool):
    name = "write_file"
    description = "Write a UTF-8 text file inside the workspace."
    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Relative path inside the workspace.",
            },
            "content": {"type": "string", "description": "Text content to write."},
        },
        "required": ["path", "content"],
    }

    def __init__(self, workspace: Path):
        self.workspace = workspace

    def execute(self, arguments: dict[str, Any]) -> str:
        target = _resolve_workspace_path(self.workspace, str(arguments["path"]))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(str(arguments["content"]), encoding="utf-8")
        return f"wrote {target.relative_to(self.workspace)}"


def _resolve_workspace_path(workspace: Path, raw_path: str) -> Path:
    candidate = (workspace / raw_path).resolve()
    workspace_root = workspace.resolve()
    if workspace_root not in candidate.parents and candidate != workspace_root:
        raise ValueError("path escapes the workspace")
    return candidate
