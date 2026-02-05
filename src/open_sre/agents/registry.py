"""Agent registry implementation."""

from open_sre.agents.protocols import AgentRegistry, AgentRunner


class AgentNotFoundError(Exception):
    """Raised when an agent is not found in the registry."""

    def __init__(self, name: str) -> None:
        self.name = name
        super().__init__(f"Agent not found: {name}")


class AgentRegistryImpl(AgentRegistry):
    """Registry for managing agent instances.

    Implements the AgentRegistry protocol for storing and
    retrieving agents by name.
    """

    def __init__(self) -> None:
        """Initialize an empty agent registry."""
        self._agents: dict[str, AgentRunner] = {}

    def register(self, agent: AgentRunner) -> None:
        """Register an agent in the registry.

        Args:
            agent: The agent to register.
        """
        self._agents[agent.name] = agent

    def get(self, name: str) -> AgentRunner:
        """Get an agent by name.

        Args:
            name: The name of the agent to retrieve.

        Returns:
            AgentRunner: The registered agent.

        Raises:
            AgentNotFoundError: If no agent with the given name exists.
        """
        if name not in self._agents:
            raise AgentNotFoundError(name)
        return self._agents[name]

    def list(self) -> list[str]:
        """List all registered agent names.

        Returns:
            list[str]: Names of all registered agents.
        """
        return list(self._agents.keys())

    def unregister(self, name: str) -> None:
        """Remove an agent from the registry.

        Args:
            name: The name of the agent to remove.

        Raises:
            AgentNotFoundError: If no agent with the given name exists.
        """
        if name not in self._agents:
            raise AgentNotFoundError(name)
        del self._agents[name]
