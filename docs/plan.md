# Open SRE Agent Platform - Plan

## Overview

An AI-powered SRE agent platform running in AKS that provides intelligent cluster diagnostics, troubleshooting, and operational recommendations. Agents are defined via YAML and orchestrated through a hub-and-spoke model.

## Goals

- YAML-defined agents with configurable models, tools, and system prompts
- Containerized deployment to AKS
- Read-only tool access (kubectl, az cli, helm, prometheus)
- Hub-and-spoke orchestration pattern
- Multi-provider LLM support via LiteLLM
- gRPC Connect API (proto + HTTP compatible)
- Streaming interaction mode

## Non-Goals (Prototype Phase)

- Full CI/CD pipeline
- Production hardening
- Comprehensive monitoring/alerting
- Cron/scheduled execution (designed for future support)
- Write operations (agents suggest commands, humans execute)

## Architecture

### Components

1. **API Server** - gRPC Connect service handling client interactions
2. **Orchestrator Agent** - Routes queries and spawns sub-agents as tool calls
3. **Sub-Agents** - Specialized agents (pod diagnostics, networking, etc.)
4. **Tool Runtime** - Executes CLI tools (kubectl, az, helm) with read-only access
5. **LLM Gateway** - LiteLLM for multi-provider model access

### Data Flow

```
Client (gRPC Connect)
       │
       ▼
   API Server (streaming)
       │
       ▼
   Orchestrator Agent
       │
       ├──► Sub-Agent A (e.g., pod diagnostics)
       │         │
       │         ▼
       │    Tool Runtime (kubectl)
       │
       └──► Sub-Agent B (e.g., networking)
                 │
                 ▼
            Tool Runtime (az cli)
```

### Agent Definition (YAML)

```yaml
name: pod-diagnostics
description: Diagnoses pod issues including crashes, pending states, and resource problems
model: gpt-4o
tools:
  - kubectl
  - prometheus
system_prompt: |
  You are a Kubernetes pod diagnostics specialist. Analyze pod issues
  and provide clear explanations and remediation steps.
  
  When you cannot fix an issue directly, provide the exact commands
  the operator should run with explanations.
```

## Technology Choices

| Component | Technology | Rationale |
|-----------|------------|-----------|
| Orchestration | LangGraph | Native tool-call-as-agent pattern |
| Multi-LLM | LiteLLM | Provider abstraction, easy switching |
| API | gRPC Connect | Proto + HTTP, streaming support |
| Language | Python | LangGraph/LiteLLM ecosystem |
| Container | Docker | Standard, AKS-native |
| Config | YAML + Pydantic | Validation, type safety |

## Security Model (Prototype)

- Read-only tool access
- Configurable auth mechanism (placeholder for various auth types)
- Agents suggest write commands, humans execute manually
- Tool execution sandboxed to container

## Interaction Model

- Streaming responses via gRPC Connect
- Transport-agnostic interface (supports future cron triggers)
- Orchestrator maintains session context in-memory
- Sub-agents are stateless (receive context per invocation)

## Future Considerations

- Persistent state (conversation history, incident summaries)
- Human-in-the-loop approval for write operations
- Cron-triggered proactive scans
- Multi-cluster support
- Audit logging
