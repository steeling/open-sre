"""Agent layer protocols."""

from typing import Protocol

from open_sre.core.types import AgentEventStream, AgentRequest


class AgentRunner(Protocol):
    """Runs an agent and streams events."""

    async def run(self, request: AgentRequest) -> AgentEventStream:
        """
        Execute the agent with the given request.

        Yields AgentEvent objects as the agent processes.
        Caller is responsible for iterating the stream.
        """
        ...


class AgentRegistry(Protocol):
    """Manages available agents."""

    def get(self, name: str) -> AgentRunner:
        """Get an agent by name. Raises AgentNotFoundError if missing."""
        ...

    def list(self) -> list[str]:
        """List all registered agent names."""
        ...
