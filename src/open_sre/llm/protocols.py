"""LLM layer protocols."""

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class Message:
    """A single message in a conversation."""

    role: str  # "system", "user", "assistant", "tool"
    content: str
    tool_call_id: str | None = None


@dataclass(frozen=True)
class ToolDefinition:
    """Tool definition for the LLM."""

    name: str
    description: str
    parameters: dict  # JSON Schema


@dataclass(frozen=True)
class LLMRequest:
    """Request to the LLM."""

    model: str
    messages: tuple[Message, ...]
    tools: tuple[ToolDefinition, ...] | None = None
    temperature: float = 0.0


@dataclass(frozen=True)
class ToolCallRequest:
    """LLM requesting a tool be called."""

    id: str
    name: str
    arguments: str  # JSON string


@dataclass(frozen=True)
class LLMResponse:
    """Response from the LLM."""

    content: str | None
    tool_calls: tuple[ToolCallRequest, ...] = field(default_factory=tuple)
    finish_reason: str = "stop"


class LLMProvider(Protocol):
    """Abstraction over LLM providers."""

    async def complete(self, request: LLMRequest) -> LLMResponse:
        """Single completion request."""
        ...

    async def stream(self, request: LLMRequest) -> AsyncIterator[str]:
        """Streaming text response (no tool calls)."""
        ...
