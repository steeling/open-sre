"""Open SRE Python SDK client."""

from dataclasses import dataclass
from enum import Enum
from typing import AsyncIterator, Iterator

import httpx


class RiskLevel(Enum):
    """Risk level for suggested commands."""
    UNSPECIFIED = "RISK_LEVEL_UNSPECIFIED"
    LOW = "RISK_LEVEL_LOW"
    MEDIUM = "RISK_LEVEL_MEDIUM"
    HIGH = "RISK_LEVEL_HIGH"


@dataclass
class TextEvent:
    """Text content from the agent."""
    text: str


@dataclass
class ToolInvocationEvent:
    """A tool was invoked by the agent."""
    tool_name: str
    input: str
    output: str


@dataclass
class SuggestedCommandEvent:
    """A command the agent suggests running."""
    command: str
    explanation: str
    risk_level: RiskLevel


# Union type for all events
AgentEvent = TextEvent | ToolInvocationEvent | SuggestedCommandEvent


def _parse_event(data: dict) -> AgentEvent | None:
    """Parse a response event into a typed object."""
    if "text" in data:
        return TextEvent(text=data["text"])
    elif "tool_invocation" in data or "toolInvocation" in data:
        tool = data.get("tool_invocation") or data.get("toolInvocation")
        return ToolInvocationEvent(
            tool_name=tool.get("tool_name") or tool.get("toolName", ""),
            input=tool.get("input", ""),
            output=tool.get("output", ""),
        )
    elif "suggested_command" in data or "suggestedCommand" in data:
        cmd = data.get("suggested_command") or data.get("suggestedCommand")
        risk_str = cmd.get("risk_level") or cmd.get("riskLevel", "RISK_LEVEL_UNSPECIFIED")
        try:
            risk = RiskLevel(risk_str)
        except ValueError:
            risk = RiskLevel.UNSPECIFIED
        return SuggestedCommandEvent(
            command=cmd.get("command", ""),
            explanation=cmd.get("explanation", ""),
            risk_level=risk,
        )
    return None


class OpenSREClient:
    """
    Synchronous client for the Open SRE Agent API.
    
    Usage:
        client = OpenSREClient("http://localhost:8080")
        
        for event in client.chat("Why is my pod crashing?"):
            if isinstance(event, TextEvent):
                print(event.text, end="")
            elif isinstance(event, ToolInvocationEvent):
                print(f"[Tool: {event.tool_name}]")
            elif isinstance(event, SuggestedCommandEvent):
                print(f"Run: {event.command}")
    """

    def __init__(self, base_url: str = "http://localhost:8080", timeout: float = 300.0):
        """
        Initialize the client.
        
        Args:
            base_url: The base URL of the Open SRE server
            timeout: Request timeout in seconds (default 5 minutes for long-running agents)
        """
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._session_id: str | None = None

    def chat(
        self, 
        message: str, 
        session_id: str | None = None
    ) -> Iterator[AgentEvent]:
        """
        Send a message to the agent and stream responses.
        
        Args:
            message: The message to send
            session_id: Optional session ID for context continuity
            
        Yields:
            AgentEvent objects (TextEvent, ToolInvocationEvent, SuggestedCommandEvent)
        """
        payload = {"message": message}
        if session_id:
            payload["session_id"] = session_id
        elif self._session_id:
            payload["session_id"] = self._session_id

        with httpx.Client(timeout=self.timeout) as client:
            with client.stream(
                "POST",
                f"{self.base_url}/sre.v1.AgentService/Chat",
                json=payload,
                headers={"Content-Type": "application/json"},
            ) as response:
                response.raise_for_status()
                
                buffer = ""
                for chunk in response.iter_text():
                    buffer += chunk
                    lines = buffer.split("\n")
                    buffer = lines.pop()
                    
                    for line in lines:
                        if not line.strip():
                            continue
                        try:
                            import json
                            data = json.loads(line)
                            event = _parse_event(data)
                            if event:
                                yield event
                        except json.JSONDecodeError:
                            pass

                # Handle remaining buffer
                if buffer.strip():
                    try:
                        import json
                        data = json.loads(buffer)
                        event = _parse_event(data)
                        if event:
                            yield event
                    except json.JSONDecodeError:
                        pass

    def list_agents(self) -> list[str]:
        """
        List available agents.
        
        Returns:
            List of agent names
        """
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(
                f"{self.base_url}/sre.v1.AgentService/ListAgents",
                json={},
                headers={"Content-Type": "application/json"},
            )
            response.raise_for_status()
            data = response.json()
            return data.get("names", [])

    def health_check(self) -> bool:
        """Check if the server is healthy."""
        try:
            with httpx.Client(timeout=5.0) as client:
                response = client.get(f"{self.base_url}/health")
                return response.status_code == 200
        except Exception:
            return False


class AsyncOpenSREClient:
    """
    Async client for the Open SRE Agent API.
    
    Usage:
        async with AsyncOpenSREClient("http://localhost:8080") as client:
            async for event in client.chat("Why is my pod crashing?"):
                if isinstance(event, TextEvent):
                    print(event.text, end="")
    """

    def __init__(self, base_url: str = "http://localhost:8080", timeout: float = 300.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._client: httpx.AsyncClient | None = None
        self._session_id: str | None = None

    async def __aenter__(self) -> "AsyncOpenSREClient":
        self._client = httpx.AsyncClient(timeout=self.timeout)
        return self

    async def __aexit__(self, *args) -> None:
        if self._client:
            await self._client.aclose()

    async def chat(
        self, 
        message: str, 
        session_id: str | None = None
    ) -> AsyncIterator[AgentEvent]:
        """
        Send a message to the agent and stream responses.
        
        Args:
            message: The message to send
            session_id: Optional session ID for context continuity
            
        Yields:
            AgentEvent objects
        """
        if not self._client:
            raise RuntimeError("Client not initialized. Use 'async with' context manager.")

        payload = {"message": message}
        if session_id:
            payload["session_id"] = session_id
        elif self._session_id:
            payload["session_id"] = self._session_id

        async with self._client.stream(
            "POST",
            f"{self.base_url}/sre.v1.AgentService/Chat",
            json=payload,
            headers={"Content-Type": "application/json"},
        ) as response:
            response.raise_for_status()
            
            buffer = ""
            async for chunk in response.aiter_text():
                buffer += chunk
                lines = buffer.split("\n")
                buffer = lines.pop()
                
                for line in lines:
                    if not line.strip():
                        continue
                    try:
                        import json
                        data = json.loads(line)
                        event = _parse_event(data)
                        if event:
                            yield event
                    except json.JSONDecodeError:
                        pass

            if buffer.strip():
                try:
                    import json
                    data = json.loads(buffer)
                    event = _parse_event(data)
                    if event:
                        yield event
                except json.JSONDecodeError:
                    pass

    async def list_agents(self) -> list[str]:
        """List available agents."""
        if not self._client:
            raise RuntimeError("Client not initialized. Use 'async with' context manager.")
            
        response = await self._client.post(
            f"{self.base_url}/sre.v1.AgentService/ListAgents",
            json={},
            headers={"Content-Type": "application/json"},
        )
        response.raise_for_status()
        data = response.json()
        return data.get("names", [])

    async def health_check(self) -> bool:
        """Check if the server is healthy."""
        if not self._client:
            return False
        try:
            response = await self._client.get(f"{self.base_url}/health")
            return response.status_code == 200
        except Exception:
            return False


# Convenience function for one-off usage
def chat(message: str, base_url: str = "http://localhost:8080") -> Iterator[AgentEvent]:
    """
    Convenience function for quick one-off chats.
    
    Usage:
        from open_sre.sdk import chat, TextEvent
        
        for event in chat("What's wrong with my cluster?"):
            if isinstance(event, TextEvent):
                print(event.text, end="")
    """
    client = OpenSREClient(base_url)
    yield from client.chat(message)
