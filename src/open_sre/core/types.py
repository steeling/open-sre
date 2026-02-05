"""Domain types for Open SRE."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from open_sre.storage.protocols import ChatMessage


class RiskLevel(Enum):
    """Risk level for suggested commands."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass(frozen=True)
class AgentRequest:
    """Input to an agent invocation."""

    message: str
    session_id: str | None = None
    history: list["ChatMessage"] | None = None


@dataclass(frozen=True)
class TextContent:
    """Plain text output from agent."""

    text: str


@dataclass(frozen=True)
class ToolInvocation:
    """Record of a tool being called."""

    tool_name: str
    input: str
    output: str


@dataclass(frozen=True)
class SuggestedCommand:
    """A command the agent recommends the human run."""

    command: str
    explanation: str
    risk_level: RiskLevel


# Union of all possible event types streamed from an agent
type AgentEvent = TextContent | ToolInvocation | SuggestedCommand

# The streaming response type
type AgentEventStream = AsyncIterator[AgentEvent]
