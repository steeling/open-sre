"""Base agent implementation."""

from abc import abstractmethod
from collections.abc import AsyncIterator

from open_sre.agents.protocols import AgentRunner
from open_sre.config.schemas import AgentConfig
from open_sre.core.types import AgentEvent, AgentRequest
from open_sre.llm.protocols import LLMProvider
from open_sre.tools.protocols import Tool


class BaseAgent(AgentRunner):
    """Base agent class implementing the AgentRunner protocol.

    Provides common functionality for all agents. Subclasses must
    implement the run method.
    """

    def __init__(
        self,
        config: AgentConfig,
        llm_provider: LLMProvider,
        tools: list[Tool],
    ) -> None:
        """Initialize the base agent.

        Args:
            config: Agent configuration loaded from YAML.
            llm_provider: LLM provider for completions.
            tools: List of tools available to this agent.
        """
        self._config = config
        self._llm_provider = llm_provider
        self._tools = tools
        self._tools_by_name = {tool.name: tool for tool in tools}

    @property
    def name(self) -> str:
        """Return the agent name."""
        return self._config.name

    @property
    def description(self) -> str:
        """Return the agent description."""
        return self._config.description

    @property
    def config(self) -> AgentConfig:
        """Return the agent configuration."""
        return self._config

    @abstractmethod
    async def run(self, request: AgentRequest) -> AsyncIterator[AgentEvent]:
        """Execute the agent with the given request.

        Args:
            request: The agent request containing the prompt and context.

        Yields:
            AgentEvent: Events produced during agent execution.
        """
        # Must be implemented by subclasses
        raise NotImplementedError
        # Yield is needed to make this an async generator
        yield  # type: ignore[misc]
