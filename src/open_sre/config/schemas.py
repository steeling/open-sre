"""Pydantic schemas for agent configuration."""

from pydantic import BaseModel, Field


class AgentConfig(BaseModel):
    """Configuration for an agent loaded from YAML."""

    name: str = Field(..., description="Unique agent identifier")
    description: str = Field(..., description="Human-readable agent description")
    model: str = Field(..., description="LLM model identifier (e.g., 'gpt-4')")
    tools: list[str] = Field(default_factory=list, description="List of tool names available to this agent")
    sub_agents: list[str] = Field(default_factory=list, description="List of sub-agent names this agent can delegate to")
    system_prompt: str = Field(..., description="System prompt defining agent behavior")

    model_config = {"frozen": True}
