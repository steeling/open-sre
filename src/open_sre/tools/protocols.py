"""Tool layer protocols."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ToolCall:
    """Input to a tool."""

    name: str
    arguments: dict[str, str]


@dataclass(frozen=True)
class ToolResult:
    """Output from a tool."""

    success: bool
    output: str
    error: str | None = None


class Tool(Protocol):
    """A tool that can be invoked by an agent."""

    @property
    def name(self) -> str:
        """Unique identifier for the tool."""
        ...

    @property
    def description(self) -> str:
        """Human-readable description for the LLM."""
        ...

    @property
    def parameters_schema(self) -> dict:
        """JSON Schema for the tool's parameters."""
        ...

    async def execute(self, call: ToolCall) -> ToolResult:
        """
        Execute the tool with the given arguments.

        Must not raise exceptions — errors returned in ToolResult.
        """
        ...


class ToolRegistry(Protocol):
    """Manages available tools."""

    def get(self, name: str) -> Tool:
        """Get a tool by name. Raises ToolNotFoundError if missing."""
        ...

    def get_many(self, names: list[str]) -> list[Tool]:
        """Get multiple tools. Raises if any missing."""
        ...
