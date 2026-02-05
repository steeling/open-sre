"""Application entrypoint for Open SRE."""

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import uvicorn
from starlette.applications import Starlette

from open_sre.agents.loader import load_all_agents
from open_sre.agents.registry import AgentRegistryImpl
from open_sre.agents.tool_calling import ToolCallingAgent
from open_sre.api.handlers import AgentServiceHandler
from open_sre.api.server import create_app, setup_log_buffer
from open_sre.tools.kubectl import KubectlTool
from open_sre.tools.helm import HelmTool
from open_sre.tools.protocols import Tool

# Configure logging
log_level = logging.DEBUG if os.environ.get("LOG_LEVEL") == "DEBUG" else logging.INFO
logging.basicConfig(
    level=log_level,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Set up in-memory log buffer for UI
setup_log_buffer()


def create_tools() -> dict[str, Tool]:
    """Create all available tools."""
    tools: dict[str, Tool] = {}
    
    # kubectl tool - register under multiple names for YAML compatibility
    try:
        kubectl = KubectlTool()
        tools["kubectl"] = kubectl
        tools["kubectl_get"] = kubectl
        tools["kubectl_describe"] = kubectl
        tools["kubectl_logs"] = kubectl
        tools["kubectl_top"] = kubectl
        logger.info("Created kubectl tool")
    except Exception as e:
        logger.warning(f"Failed to create KubectlTool: {e}")
    
    # helm tool
    try:
        helm = HelmTool()
        tools["helm"] = helm
        logger.info("Created helm tool")
    except Exception as e:
        logger.warning(f"Failed to create HelmTool: {e}")
    
    logger.info(f"Created {len(set(tools.values()))} unique tools")
    return tools


def load_agents_from_yaml(agents_dir: Path, tools: dict[str, Tool]) -> dict[str, ToolCallingAgent]:
    """Load agents from YAML configs and wire up tools."""
    agents: dict[str, ToolCallingAgent] = {}
    
    if not agents_dir.exists():
        logger.warning(f"Agents directory not found: {agents_dir}")
        return agents
    
    try:
        configs = load_all_agents(agents_dir)
        logger.info(f"Loaded {len(configs)} agent configs from {agents_dir}")
    except Exception as e:
        logger.error(f"Failed to load agent configs: {e}")
        return agents
    
    # First pass: create all agents without sub-agents
    for config in configs:
        # Filter tools for this agent
        agent_tools = {}
        for tool_name in config.tools:
            if tool_name in tools:
                agent_tools[tool_name] = tools[tool_name]
            elif tool_name in ("suggest_command", "delegate_agent", "web_fetch", "az_aks"):
                # These are built-in or not yet implemented - skip silently
                pass
            else:
                logger.warning(f"Agent '{config.name}' references unknown tool: {tool_name}")
        
        agent = ToolCallingAgent(
            config=config,
            tools=agent_tools,
            sub_agents=None,  # Will wire up in second pass
        )
        agents[config.name] = agent
        logger.info(f"Created agent '{config.name}' with {len(agent_tools)} tools")
    
    # Second pass: wire up sub-agents
    for config in configs:
        if config.sub_agents:
            sub_agents = {}
            for sub_name in config.sub_agents:
                if sub_name in agents:
                    sub_agents[sub_name] = agents[sub_name]
                else:
                    # Sub-agent not found - might be defined elsewhere
                    logger.debug(f"Agent '{config.name}' references sub-agent not loaded: {sub_name}")
            
            if sub_agents:
                agents[config.name]._sub_agents = sub_agents
                logger.info(f"Wired {len(sub_agents)} sub-agents to '{config.name}'")
    
    return agents


@asynccontextmanager
async def lifespan(app: Starlette) -> AsyncIterator[dict[str, Any]]:
    """Application lifespan for startup/shutdown."""
    logger.info("Starting Open SRE server")
    yield {}
    logger.info("Shutting down Open SRE server")


def create_application() -> Starlette:
    """
    Wire up dependencies and create the application.

    This is the composition root where all dependencies are assembled.
    """
    # Create tools
    tools = create_tools()
    
    # Load agents from YAML
    agents_dir = Path("/app/agents")
    if not agents_dir.exists():
        # Try local path for development
        agents_dir = Path(__file__).parent.parent.parent.parent / "agents"
    
    logger.info(f"Loading agents from: {agents_dir}")
    agents = load_agents_from_yaml(agents_dir, tools)
    
    # Create agent registry
    registry = AgentRegistryImpl()
    
    # Register all agents
    for name, agent in agents.items():
        registry.register(agent)
        logger.info(f"Registered agent: {name}")
    
    # Verify we have an orchestrator
    if "orchestrator" not in agents:
        logger.error("No orchestrator agent found! Check agents/ directory.")
        logger.error(f"Available agents: {list(agents.keys())}")
    else:
        logger.info(f"Orchestrator ready with {len(agents['orchestrator']._sub_agents)} sub-agents")
    
    # Create service handler
    handler = AgentServiceHandler(registry)

    # Create and return the ASGI app
    return create_app(handler, lifespan=lifespan)


# Create the app instance for uvicorn
app = create_application()


def main() -> None:
    """CLI entrypoint for running the server."""
    import argparse

    parser = argparse.ArgumentParser(description="Open SRE Agent Server")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8080, help="Port to bind to")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload")
    parser.add_argument("--log-level", default="info", help="Log level")
    args = parser.parse_args()

    uvicorn.run(
        "open_sre.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        log_level=args.log_level,
    )


if __name__ == "__main__":
    main()
