# Open SRE - Project Structure

```
open-sre/
├── README.md
├── pyproject.toml              # Python project config (uv/poetry)
├── buf.yaml                    # Buf module configuration
├── buf.gen.yaml                # Buf code generation config
├── Dockerfile
├── docker-compose.yaml         # Local dev environment
│
├── proto/                      # gRPC Connect definitions
│   └── sre/
│       └── v1/
│           ├── agent.proto     # Agent service definitions
│           └── types.proto     # Shared message types
│
├── src/
│   └── open_sre/
│       ├── __init__.py
│       │
│       ├── api/                # gRPC Connect server
│       │   ├── __init__.py
│       │   ├── server.py       # Connect server setup
│       │   └── handlers.py     # Request handlers
│       │
│       ├── agents/             # Agent implementations
│       │   ├── __init__.py
│       │   ├── base.py         # Base agent class
│       │   ├── orchestrator.py # Main orchestrator
│       │   └── loader.py       # YAML agent loader
│       │
│       ├── tools/              # Tool implementations
│       │   ├── __init__.py
│       │   ├── base.py         # Base tool interface
│       │   ├── kubectl.py      # kubectl wrapper
│       │   ├── az.py           # az cli wrapper
│       │   ├── helm.py         # helm wrapper
│       │   └── prometheus.py   # prometheus query tool
│       │
│       ├── llm/                # LLM integration
│       │   ├── __init__.py
│       │   └── provider.py     # LiteLLM wrapper
│       │
│       ├── config/             # Configuration
│       │   ├── __init__.py
│       │   ├── settings.py     # App settings (Pydantic)
│       │   └── schemas.py      # Agent YAML schema
│       │
│       └── core/               # Core utilities
│           ├── __init__.py
│           └── context.py      # Session context management
│
├── agents/                     # Agent YAML definitions
│   ├── orchestrator.yaml
│   ├── pod-diagnostics.yaml
│   ├── networking.yaml
│   └── resource-analysis.yaml
│
├── config/                     # Runtime configuration
│   └── settings.yaml           # Environment-specific settings
│
├── tests/
│   ├── __init__.py
│   ├── test_agents/
│   ├── test_tools/
│   └── test_api/
│
└── scripts/
    ├── gen-proto.sh            # Generate proto code
    └── dev.sh                  # Local dev startup
```

## Key Abstractions

### Layers

1. **API Layer** (`src/open_sre/api/`)
   - gRPC Connect server
   - Streaming response handling
   - Request validation

2. **Agent Layer** (`src/open_sre/agents/`)
   - LangGraph-based agent execution
   - YAML loading and validation
   - Orchestrator routing logic

3. **Tool Layer** (`src/open_sre/tools/`)
   - CLI wrapper implementations
   - Read-only command execution
   - Output parsing and formatting

4. **LLM Layer** (`src/open_sre/llm/`)
   - LiteLLM abstraction
   - Model configuration
   - Token/cost tracking (future)

### Configuration Hierarchy

```
config/settings.yaml      # Runtime settings (LLM endpoints, etc.)
agents/*.yaml             # Agent definitions
Environment variables     # Secrets, overrides
```

## Proto Structure

### agent.proto

```protobuf
syntax = "proto3";

package sre.v1;

service AgentService {
  rpc Chat(ChatRequest) returns (stream ChatResponse);
  rpc ListAgents(ListAgentsRequest) returns (ListAgentsResponse);
}

message ChatRequest {
  string message = 1;
  string session_id = 2;  // Optional, for context continuity
}

message ChatResponse {
  oneof content {
    string text = 1;
    ToolInvocation tool_invocation = 2;
    SuggestedCommand suggested_command = 3;
  }
}

message ToolInvocation {
  string tool_name = 1;
  string input = 2;
  string output = 3;
}

message SuggestedCommand {
  string command = 1;
  string explanation = 2;
  string risk_level = 3;  // low, medium, high
}
```

## Dependencies

```toml
[project]
dependencies = [
    "langgraph>=0.2",
    "litellm>=1.40",
    "connectrpc>=0.6",      # Connect-RPC Python
    "grpclib>=0.4",         # Async gRPC support
    "protobuf>=5.0",
    "pydantic>=2.0",
    "pyyaml>=6.0",
    "uvicorn>=0.27",
    "httpx>=0.27",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "ruff>=0.3",
]
```

## Buf Setup

Install buf: `brew install bufbuild/buf/buf`

Generate proto code: `./scripts/gen-proto.sh`
