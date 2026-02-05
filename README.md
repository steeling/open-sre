# Open SRE

AI-powered Site Reliability Engineering agent framework built with LangGraph.

## Overview

Open SRE is a modular, extensible framework for building AI agents that assist with site reliability engineering tasks. It leverages LLMs to analyze incidents, diagnose issues, and recommend remediation actions.

## Features

- **Modular Agent Architecture**: Built on LangGraph for flexible, composable agent workflows
- **Multi-LLM Support**: Uses LiteLLM for provider-agnostic LLM integration
- **Extensible Tool System**: gRPC-based tool protocol for integrating external systems
- **Hot-Reload Development**: Docker Compose setup for rapid iteration

## Requirements

- Python 3.12+
- Docker and Docker Compose (for containerized development)

## Installation

### Local Development

```bash
# Clone the repository
git clone https://github.com/your-org/open-sre.git
cd open-sre

# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Install with dev dependencies
pip install -e ".[dev]"
```

### Docker Development

```bash
# Build and start services
docker compose up --build

# The agent will be available at http://localhost:8080
```

## Configuration

Set the following environment variables:

| Variable | Description | Default |
|----------|-------------|---------|
| `LITELLM_MODEL` | LLM model to use | `gpt-4o` |
| `OPENAI_API_KEY` | OpenAI API key | - |
| `ANTHROPIC_API_KEY` | Anthropic API key | - |
| `LOG_LEVEL` | Logging level | `INFO` |

## Project Structure

```
open-sre/
├── src/open_sre/
│   ├── agents/       # Agent implementations
│   ├── core/         # Core types and utilities
│   ├── llm/          # LLM integration layer
│   └── tools/        # Tool implementations
├── proto/            # Protocol buffer definitions
├── tests/            # Test suite
└── docs/             # Documentation
```

## Development

### Running Tests

```bash
pytest
```

### Linting

```bash
ruff check src/
ruff format src/
```

### Building Protos

```bash
python -m grpc_tools.protoc -I proto --python_out=src --grpc_python_out=src proto/sre/v1/*.proto
```

## License

Apache 2.0
