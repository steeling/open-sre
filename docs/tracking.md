# Open SRE - Development Tracking

## Phase 1: Foundation

| Task | Status | Notes |
|------|--------|-------|
| Initialize Python project (pyproject.toml) | ✅ Done | buf + connectrpc |
| Define proto files | ✅ Done | agent.proto, types.proto |
| Set up gRPC Connect server | ✅ Done | API layer with Starlette |
| Create base agent class | ✅ Done | LangGraph integration |
| Create YAML agent loader | ✅ Done | Pydantic validation |
| Implement LiteLLM provider wrapper | ✅ Done | |

## Phase 2: Tools

| Task | Status | Notes |
|------|--------|-------|
| Base tool interface | ✅ Done | Abstract class, read-only flag |
| kubectl tool | ✅ Done | get, describe, logs, top, explain |
| az cli tool | ✅ Done | aks commands |
| helm tool | ✅ Done | list, status, get, history, show |
| prometheus tool | ✅ Done | Query and query_range |

## Phase 3: First Agent

| Task | Status | Notes |
|------|--------|-------|
| Pod diagnostics agent YAML | ✅ Done | |
| Test agent end-to-end | ⬜ Not Started | |
| Suggested command output | ✅ Done | In orchestrator |

## Phase 4: Orchestrator

| Task | Status | Notes |
|------|--------|-------|
| Orchestrator agent | ✅ Done | LangGraph-based |
| Agent-as-tool pattern | ✅ Done | Sub-agents as tools |
| Context passing | ✅ Done | Session state |

## Phase 5: Containerization

| Task | Status | Notes |
|------|--------|-------|
| Dockerfile | ✅ Done | |
| docker-compose for local dev | ✅ Done | |
| Basic Kubernetes manifests | ✅ Done | Kustomize base + dev overlay |

---

## Decisions Log

| Date | Decision | Rationale |
|------|----------|-----------|
| 2026-02-05 | gRPC Connect for API | Proto + HTTP compatible, streaming |
| 2026-02-05 | LangGraph for orchestration | Native tool-call-as-agent pattern |
| 2026-02-05 | LiteLLM for multi-provider | Easy model switching |
| 2026-02-05 | Read-only tools initially | Safety, prototype scope |
| 2026-02-05 | Hub-and-spoke orchestration | Simpler than agent-to-agent |
| 2026-02-05 | Ephemeral state | Prototype simplicity, interface for future |

---

## Open Questions

- [ ] Which specific kubectl commands should be allowed?
- [ ] Default LLM model for prototyping (GPT-4o, Claude, etc.)?
- [ ] Local development: use kind/minikube or connect to real cluster?
- [ ] Proto package naming convention?

---

## Blockers

_None currently_

---

## Next Actions

1. Initialize project with pyproject.toml
2. Define proto files
3. Scaffold directory structure
4. Implement base agent class with LangGraph
