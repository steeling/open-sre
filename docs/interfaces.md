# Open SRE - Interfaces & Type Boundaries

This document defines the contracts between layers to ensure loose coupling and clean abstractions.

## Design Principles

1. **Depend on abstractions, not implementations** — All cross-layer communication uses protocols/interfaces
2. **Data objects are immutable** — Use frozen dataclasses/Pydantic models for DTOs
3. **No framework types at boundaries** — LangGraph, LiteLLM types stay within their layers
4. **Errors are explicit** — Custom exception hierarchy, no raw exceptions crossing boundaries

---

## Layer Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                        API Layer                            │
│  Handles: gRPC Connect, streaming, request/response mapping │
│  Exposes: AgentServiceHandler                               │
│  Consumes: AgentRunner                                      │
└─────────────────────────────────────────────────────────────┘
                              │
                              │ AgentRequest / AgentEvent (stream)
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                       Agent Layer                           │
│  Handles: LangGraph orchestration, agent lifecycle          │
│  Exposes: AgentRunner, AgentRegistry                        │
│  Consumes: Tool, LLMProvider                                │
└─────────────────────────────────────────────────────────────┘
                      │                 │
     ToolCall/Result  │                 │  LLMRequest/LLMResponse
                      ▼                 ▼
┌────────────────────────────┐  ┌────────────────────────────┐
│        Tool Layer          │  │        LLM Layer           │
│  Handles: CLI execution    │  │  Handles: LiteLLM calls    │
│  Exposes: Tool protocol    │  │  Exposes: LLMProvider      │
│  Consumes: (external CLIs) │  │  Consumes: (external APIs) │
└────────────────────────────┘  └────────────────────────────┘
```

---

## Shared Types (Domain Objects)

These types are owned by the core module and used across all layers.

```python
# src/open_sre/core/types.py

from dataclasses import dataclass
from enum import Enum
from typing import AsyncIterator

class RiskLevel(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

@dataclass(frozen=True)
class AgentRequest:
    """Input to an agent invocation."""
    message: str
    session_id: str | None = None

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
AgentEvent = TextContent | ToolInvocation | SuggestedCommand

# The streaming response type
AgentEventStream = AsyncIterator[AgentEvent]
```

---

## Agent Layer Interfaces

### AgentRunner Protocol

The primary interface consumed by the API layer.

```python
# src/open_sre/agents/protocols.py

from typing import Protocol
from open_sre.core.types import AgentRequest, AgentEventStream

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
```

### Agent Configuration (from YAML)

```python
# src/open_sre/config/schemas.py

from pydantic import BaseModel, Field

class AgentConfig(BaseModel):
    """Schema for agent YAML files."""
    name: str
    description: str
    model: str  # e.g., "gpt-4o", "claude-3-opus"
    tools: list[str] = Field(default_factory=list)
    system_prompt: str
    
    class Config:
        frozen = True
```

---

## Tool Layer Interfaces

### Tool Protocol

```python
# src/open_sre/tools/protocols.py

from typing import Protocol
from dataclasses import dataclass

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
```

### Tool Example (kubectl)

```python
# Illustrative implementation shape

class KubectlTool:
    """kubectl CLI wrapper — read-only operations only."""
    
    name = "kubectl"
    description = "Query Kubernetes cluster resources"
    
    # Allowed subcommands (read-only)
    ALLOWED_COMMANDS = {"get", "describe", "logs", "top"}
    
    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "kubectl subcommand (get, describe, logs, top)"
                },
                "args": {
                    "type": "string", 
                    "description": "Arguments to pass to kubectl"
                }
            },
            "required": ["command", "args"]
        }
    
    async def execute(self, call: ToolCall) -> ToolResult:
        # Validate command is read-only
        # Execute subprocess
        # Return ToolResult
        ...
```

---

## LLM Layer Interfaces

### LLMProvider Protocol

Abstracts LiteLLM so the agent layer doesn't depend on it directly.

```python
# src/open_sre/llm/protocols.py

from typing import Protocol, AsyncIterator
from dataclasses import dataclass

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
    messages: list[Message]
    tools: list[ToolDefinition] | None = None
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
    tool_calls: list[ToolCallRequest]
    finish_reason: str

class LLMProvider(Protocol):
    """Abstraction over LLM providers."""
    
    async def complete(self, request: LLMRequest) -> LLMResponse:
        """Single completion request."""
        ...
    
    async def stream(self, request: LLMRequest) -> AsyncIterator[str]:
        """Streaming text response (no tool calls)."""
        ...
```

---

## API Layer Interfaces

### Handler Protocol

```python
# src/open_sre/api/protocols.py

from typing import Protocol, AsyncIterator

# Proto-generated types (conceptual)
from open_sre.proto.sre.v1 import ChatRequest, ChatResponse

class AgentServiceHandler(Protocol):
    """gRPC Connect service handler."""
    
    async def chat(self, request: ChatRequest) -> AsyncIterator[ChatResponse]:
        """Handle a chat request, streaming responses."""
        ...
    
    async def list_agents(self) -> list[str]:
        """List available agents."""
        ...
```

### Mapping Functions

The API layer owns the translation between proto types and domain types.

```python
# src/open_sre/api/mappers.py

from open_sre.core.types import AgentRequest, AgentEvent, TextContent, ToolInvocation, SuggestedCommand
from open_sre.proto.sre.v1 import ChatRequest, ChatResponse

def to_agent_request(proto: ChatRequest) -> AgentRequest:
    """Convert proto request to domain object."""
    return AgentRequest(
        message=proto.message,
        session_id=proto.session_id or None
    )

def to_chat_response(event: AgentEvent) -> ChatResponse:
    """Convert domain event to proto response."""
    match event:
        case TextContent(text=text):
            return ChatResponse(text=text)
        case ToolInvocation(tool_name=name, input=inp, output=out):
            return ChatResponse(tool_invocation=...)
        case SuggestedCommand(command=cmd, explanation=exp, risk_level=risk):
            return ChatResponse(suggested_command=...)
```

---

## Error Hierarchy

```python
# src/open_sre/core/errors.py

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
```

---

## Dependency Injection

Use constructor injection to wire components together.

```python
# src/open_sre/agents/orchestrator.py

class OrchestratorAgent:
    """Main orchestrator that routes to sub-agents."""
    
    def __init__(
        self,
        llm_provider: LLMProvider,
        tool_registry: ToolRegistry,
        agent_registry: AgentRegistry,
    ):
        self._llm = llm_provider
        self._tools = tool_registry
        self._agents = agent_registry
    
    async def run(self, request: AgentRequest) -> AgentEventStream:
        # Uses injected dependencies, no direct imports of implementations
        ...
```

```python
# src/open_sre/main.py (composition root)

def create_app() -> AgentServiceHandler:
    """Wire up all dependencies."""
    
    # Create implementations
    llm_provider = LiteLLMProvider(settings.llm_config)
    tool_registry = ToolRegistryImpl([KubectlTool(), AzTool(), ...])
    agent_registry = YamlAgentRegistry(Path("agents/"), llm_provider, tool_registry)
    
    # Create orchestrator
    orchestrator = OrchestratorAgent(llm_provider, tool_registry, agent_registry)
    
    # Create API handler
    return AgentServiceHandlerImpl(orchestrator)
```

---

## Summary: What Each Layer Knows

| Layer | Knows About | Does NOT Know About |
|-------|-------------|---------------------|
| API | Proto types, domain types, mappers | LangGraph, LiteLLM, subprocess |
| Agent | Domain types, Tool protocol, LLMProvider protocol | gRPC, LiteLLM internals, subprocess |
| Tool | ToolCall, ToolResult | LangGraph, LLM, proto |
| LLM | LLMRequest, LLMResponse | Agents, Tools, proto |
| Core | Domain types only | Everything else |
