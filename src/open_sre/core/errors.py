"""Exception hierarchy for Open SRE."""


class OpenSREError(Exception):
    """Base exception for all Open SRE errors."""

    pass


class AgentError(OpenSREError):
    """Agent-related errors."""

    pass


class AgentNotFoundError(AgentError):
    """Requested agent does not exist."""

    pass


class ToolError(OpenSREError):
    """Tool-related errors."""

    pass


class ToolNotFoundError(ToolError):
    """Requested tool does not exist."""

    pass


class ToolExecutionError(ToolError):
    """Tool failed to execute."""

    pass


class LLMError(OpenSREError):
    """LLM-related errors."""

    pass


class LLMRateLimitError(LLMError):
    """Rate limited by LLM provider."""

    pass
