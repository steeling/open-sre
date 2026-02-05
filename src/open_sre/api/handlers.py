"""API service handlers."""

import logging
from collections.abc import AsyncIterator
from typing import Any

from open_sre.agents.protocols import AgentRegistry
from open_sre.core.types import (
    AgentRequest,
    SuggestedCommand,
    TextContent,
    ToolInvocation,
)

logger = logging.getLogger(__name__)

# Simple in-memory session storage
# In production, use Redis or a database
_sessions: dict[str, list[dict[str, Any]]] = {}


class AgentServiceHandler:
    """Handler for the AgentService API methods."""

    def __init__(
        self, 
        registry: AgentRegistry,
    ) -> None:
        """
        Initialize the handler with agent registry.

        Args:
            registry: Registry to look up agents by name
        """
        self._registry = registry

    async def chat(
        self, message: str, session_id: str | None = None
    ) -> AsyncIterator[dict[str, Any]]:
        """
        Stream responses from an agent.

        Args:
            message: The user message
            session_id: Optional session ID for context

        Yields:
            Dict events as the agent processes
        """
        # Get or create session history
        if session_id:
            if session_id not in _sessions:
                _sessions[session_id] = []
                logger.info(f"Created new session: {session_id}")
            history = _sessions[session_id]
        else:
            history = []
        
        # Add user message to history
        history.append({"role": "user", "content": message})
        
        request = AgentRequest(message=message, session_id=session_id, history=history)

        # Get the orchestrator agent (or fallback)
        try:
            agent = self._registry.get("orchestrator")
        except Exception:
            try:
                agent = self._registry.get("default")
            except Exception:
                # No agents available
                yield {"text": "Error: No agents configured. Check agents/ directory.\n"}
                return

        # Collect response for history
        response_text = ""
        
        # Run the agent and stream responses
        async for event in agent.run(request):
            yield self._event_to_dict(event)
            if isinstance(event, TextContent):
                response_text += event.text
        
        # Add assistant response to history
        if response_text:
            history.append({"role": "assistant", "content": response_text})

    async def list_agents(self) -> list[str]:
        """
        List all available agents.

        Returns:
            List of agent names
        """
        return self._registry.list()

    def _event_to_dict(self, event: TextContent | ToolInvocation | SuggestedCommand) -> dict[str, Any]:
        """Convert a domain event to a JSON-serializable dict."""
        match event:
            case TextContent(text=text):
                return {"text": text}
            case ToolInvocation(tool_name=name, input=inp, output=out):
                return {
                    "tool_invocation": {
                        "tool_name": name,
                        "input": inp,
                        "output": out,
                    }
                }
            case SuggestedCommand(command=cmd, explanation=exp, risk_level=risk):
                return {
                    "suggested_command": {
                        "command": cmd,
                        "explanation": exp,
                        "risk_level": risk.value if hasattr(risk, 'value') else str(risk),
                    }
                }
            case _:
                return {"text": str(event)}
