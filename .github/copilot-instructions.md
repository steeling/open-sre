# Open SRE — Copilot Instructions

An AI-powered SRE agent platform for AKS. YAML-defined agents with hub-and-spoke orchestration, LiteLLM for multi-provider LLM access, and a Starlette HTTP API.

## Running the Platform

```bash
# Start (builds Docker image with kubectl, helm, az cli)
docker compose up --build

# UI: http://localhost:8080
# Health: http://localhost:8080/health
```

The Docker container mounts `./src` and `./agents` read-only with uvicorn `--reload`, so code changes hot-reload automatically. No rebuild needed for source changes.

### Environment Variables

Set in `docker-compose.yaml` or `.env`:

| Variable | Purpose |
|----------|---------||
| `OPEN_SRE_DEFAULT_MODEL` | LLM model (prefix with `openai/` for OpenAI-compatible endpoints) |
| `OPEN_SRE_LLM_API_KEY` | LiteLLM proxy API key |
| `OPEN_SRE_LLM_API_BASE` | LiteLLM proxy URL |
| `LOG_LEVEL` | `DEBUG` | Python log level |

### Available Models

- `openai/deepseek-r1` (default)
- `openai/deepseek-v3.1`
- `hosted_vllm/saturn-0202`

## Debugging

### Server Logs (Python)

In-memory buffer of last 500 log entries, accessible via API:

```bash
# All logs
curl -s http://localhost:8080/api/logs | python3 -m json.tool

# Filter by level
curl -s 'http://localhost:8080/api/logs?level=ERROR&limit=50'
```

Also visible in the **Logs** tab of the web UI at http://localhost:8080.

### Browser Console Logs

The UI sends `[Chat]`-prefixed console logs to the server. Read them without copy-pasting:

```bash
# Get last 100 browser console log entries
curl -s http://localhost:8080/api/console | python3 -m json.tool

# Get more
curl -s 'http://localhost:8080/api/console?limit=300'
```

These logs trace streaming lifecycle: message start, container creation, chunk parsing, handleEvent calls (including DOM `isConnected` checks), text/tool event additions.

### Docker Logs

```bash
docker compose logs --tail 100
docker compose logs -f        # follow
```

### Debug Tab (UI)

The web UI has a **Debug** tab showing all HTTP requests/responses to the API, including request bodies, response status, timing, and streamed chunks.

## Architecture

### Project Structure

```
src/open_sre/
  main.py              # Composition root: loads agents, creates tools, wires app
  agents/
    tool_calling.py     # ToolCallingAgent — core agent with LiteLLM function calling
  api/
    handlers.py         # AgentServiceHandler — session storage, chat/list_agents
    server.py           # Starlette app factory, routes, log/console buffers
  config/
    schemas.py          # AgentConfig, ToolConfig pydantic models
  core/
    types.py            # AgentRequest, TextContent, ToolInvocation, SuggestedCommand
  tools/                # kubectl, helm tool implementations
  static/
    index.html          # Web UI (single-file, 3 tabs: Chat, Debug, Logs)
agents/                 # YAML agent definitions
  orchestrator.yaml     # Hub agent — no tools, delegates to sub-agents
  network-specialist.yaml
  k8s-api-specialist.yaml
  pod-debug-specialist.yaml
  pod-diagnostics.yaml
```

### Key Classes

- **`ToolCallingAgent`** (`agents/tool_calling.py`): Runs LLM loop (max 10 iterations), handles tool calls, sub-agent delegation, `suggest_command`. Entry point: `run(request: AgentRequest)` → async iterator of events.
- **`AgentServiceHandler`** (`api/handlers.py`): HTTP handler. In-memory session storage (`_sessions` dict keyed by session_id). Streams NDJSON responses.
- **`AgentRequest`**: `message`, `session_id`, `history` (list of `{"role": ..., "content": ...}` dicts).

### API Routes

| Route | Method | Purpose |
|-------|--------|---------|
| `/` | GET | Web UI |
| `/health`, `/healthz` | GET | Health check |
| `/api/logs` | GET | Server log buffer (`?limit=N&level=LEVEL`) |
| `/api/console` | POST | Receive browser console logs |
| `/api/console` | GET | Read browser console logs (`?limit=N`) |
| `/sre.v1.AgentService/Chat` | POST | Streaming chat (`application/x-ndjson`). Body: `{"message": "...", "session_id": "..."}` |
| `/sre.v1.AgentService/ListAgents` | POST | List registered agents |

### Agent YAML Schema

```yaml
name: agent-name
description: What this agent does
model: openai/deepseek-r1       # optional, falls back to OPEN_SRE_DEFAULT_MODEL
tools:                           # list of tool names: kubectl, helm
  - kubectl
sub_agents:                      # list of agent names (for orchestrator)
  - network-specialist
system_prompt: |
  You are ...
```

### Chat Flow

1. Client POSTs to `/sre.v1.AgentService/Chat` with `{message, session_id}`
2. `handlers.py` looks up session history from `_sessions[session_id]`, appends user message
3. Orchestrator agent receives `AgentRequest(message, session_id, history)`
4. Agent calls LiteLLM with tools spec (deduped) + system prompt + history
5. Agent may call tools (kubectl, helm) or delegate to sub-agents via `delegate_to_agent`
6. Events stream back as NDJSON: `{"text": "..."}`, `{"tool_invocation": {...}}`, `{"suggested_command": {...}}`
7. Handler appends assistant response to session history

## Common Tasks

### Adding a New Agent

1. Create `agents/my-agent.yaml` with name, description, tools, system_prompt
2. If it should be reachable from orchestrator, add its name to `agents/orchestrator.yaml` → `sub_agents`
3. Hot-reload picks it up automatically (uvicorn watches `agents/`)

### Adding a New Tool

1. Implement in `src/open_sre/tools/` following the `Tool` protocol
2. Register in `create_tools()` in `main.py`
3. Reference by name in agent YAML `tools` list
