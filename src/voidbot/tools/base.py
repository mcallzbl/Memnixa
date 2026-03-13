"""Tool abstractions and registry."""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


class Tool(ABC):
    """Base tool definition."""

    name: str
    description: str
    parameters: dict[str, Any]

    @abstractmethod
    def execute(self, arguments: dict[str, Any]) -> str:
        """Execute a tool call."""

    def schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


@dataclass(slots=True)
class ToolRegistry:
    """Dynamic tool registry."""

    _tools: dict[str, Tool] = field(default_factory=dict)

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def schemas(self) -> list[dict[str, Any]]:
        return [tool.schema() for tool in self._tools.values()]

    def summaries(self) -> list[str]:
        return [f"{tool.name}: {tool.description}" for tool in self._tools.values()]

    def execute(self, name: str, arguments: dict[str, Any]) -> str:
        tool = self._tools.get(name)
        if tool is None:
            return f"Tool '{name}' is not registered."
        try:
            return tool.execute(arguments)
        except Exception as exc:
            return f"Tool '{name}' failed: {exc}"

    @staticmethod
    def stringify_result(name: str, arguments: dict[str, Any], result: str) -> str:
        preview = result if len(result) <= 4000 else result[:4000] + "\n...[truncated]"
        return json.dumps(
            {
                "tool": name,
                "arguments": arguments,
                "result": preview,
            },
            ensure_ascii=False,
            indent=2,
        )
