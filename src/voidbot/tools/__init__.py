"""Built-in tools."""

from pathlib import Path

from voidbot.tools.base import ToolRegistry
from voidbot.tools.filesystem import ListDirTool, ReadFileTool, WriteFileTool
from voidbot.tools.shell import RunCommandTool


def build_default_tool_registry(workspace: Path) -> ToolRegistry:
    """Create the default tool registry."""
    registry = ToolRegistry()
    registry.register(ListDirTool(workspace))
    registry.register(ReadFileTool(workspace))
    registry.register(WriteFileTool(workspace))
    registry.register(RunCommandTool(workspace))
    return registry
