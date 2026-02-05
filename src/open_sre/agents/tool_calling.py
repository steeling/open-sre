"""Tool-calling agent that uses LiteLLM with function calling."""

import json
import logging
import os
from collections.abc import AsyncIterator
from typing import Any

import litellm

from open_sre.config.schemas import AgentConfig
from open_sre.core.types import (
    AgentRequest,
    TextContent,
    ToolInvocation,
)
from open_sre.tools.protocols import Tool, ToolCall, ToolResult

logger = logging.getLogger(__name__)


class ToolCallingAgent:
    """Agent that uses LLM function calling to invoke tools."""

    def __init__(
        self,
        config: AgentConfig,
        tools: dict[str, Tool],
        sub_agents: dict[str, "ToolCallingAgent"] | None = None,
        api_base: str | None = None,
        api_key: str | None = None,
    ):
        self.config = config
        self.name = config.name
        self.description = config.description
        self._tools = tools
        self._sub_agents = sub_agents or {}
        
        self._api_base = api_base or os.environ.get("OPEN_SRE_LLM_API_BASE")
        self._api_key = api_key or os.environ.get("OPEN_SRE_LLM_API_KEY")
        
        # Map model from config - add openai/ prefix if needed for LiteLLM
        model = config.model
        if not "/" in model and self._api_base:
            model = f"openai/{model}"
        self._model = os.environ.get("OPEN_SRE_DEFAULT_MODEL", model)
        
        logger.info(f"Agent '{self.name}' initialized with {len(tools)} tools, {len(self._sub_agents)} sub-agents")

    def _build_tools_spec(self) -> list[dict[str, Any]]:
        """Build OpenAI-compatible tools specification."""
        tools_spec = []
        seen_tools: set[int] = set()  # Track by id() to dedupe
        
        # Add regular tools - use registry key as the function name
        for tool_name, tool in self._tools.items():
            tool_id = id(tool)
            if tool_id in seen_tools:
                continue  # Skip duplicates (same tool registered under multiple keys)
            seen_tools.add(tool_id)
            
            tools_spec.append({
                "type": "function",
                "function": {
                    "name": tool.name,  # Use tool's canonical name
                    "description": tool.description,
                    "parameters": tool.parameters_schema,
                }
            })
        
        # Add sub-agent delegation as a tool
        if self._sub_agents:
            agent_names = list(self._sub_agents.keys())
            tools_spec.append({
                "type": "function",
                "function": {
                    "name": "delegate_to_agent",
                    "description": f"Delegate a task to a specialized sub-agent. Available agents: {', '.join(agent_names)}",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "agent_name": {
                                "type": "string",
                                "description": f"Name of the agent to delegate to. Must be one of: {', '.join(agent_names)}",
                                "enum": agent_names,
                            },
                            "task": {
                                "type": "string",
                                "description": "The task or question to delegate to the sub-agent",
                            },
                        },
                        "required": ["agent_name", "task"],
                    },
                }
            })
        
        return tools_spec

    async def _execute_tool(self, name: str, arguments: dict[str, Any]) -> AsyncIterator[TextContent | ToolInvocation]:
        """Execute a tool and yield results."""
        logger.info(f"Executing tool: {name} with args: {arguments}")
        
        # Handle sub-agent delegation
        if name == "delegate_to_agent":
            agent_name = arguments.get("agent_name", "")
            task = arguments.get("task", "")
            
            if agent_name not in self._sub_agents:
                yield TextContent(text=f"Error: Unknown agent '{agent_name}'\n")
                return
            
            yield TextContent(text=f"\n--- Delegating to {agent_name} ---\n")
            sub_agent = self._sub_agents[agent_name]
            async for event in sub_agent.run(AgentRequest(message=task)):
                yield event
            yield TextContent(text=f"\n--- Returned from {agent_name} ---\n\n")
            return
        
        # Execute regular tool - look up by name (LLM calls with tool.name)
        tool = None
        for t in self._tools.values():
            if t.name == name:
                tool = t
                break
        
        if tool is None:
            yield TextContent(text=f"Error: Unknown tool '{name}'\n")
            return
        
        call = ToolCall(name=name, arguments=arguments)
        
        try:
            result = await tool.execute(call)
            yield ToolInvocation(
                tool_name=name,
                input=json.dumps(arguments),
                output=result.output if result.success else f"Error: {result.error}",
            )
        except Exception as e:
            logger.exception(f"Tool execution failed: {name}")
            yield ToolInvocation(
                tool_name=name,
                input=json.dumps(arguments),
                output=f"Error: {str(e)}",
            )

    async def run(self, request: AgentRequest) -> AsyncIterator[TextContent | ToolInvocation]:
        """Run the agent with the given request."""
        logger.info(f"Agent '{self.name}' processing: {request.message[:100]}...")
        
        # Start with system prompt
        messages = [{"role": "system", "content": self.config.system_prompt}]
        
        # Add conversation history if provided (for orchestrator)
        if request.history:
            # History contains user/assistant messages - add them all
            for msg in request.history:
                if isinstance(msg, dict) and "role" in msg and "content" in msg:
                    messages.append({"role": msg["role"], "content": msg["content"]})
            logger.info(f"Loaded {len(request.history)} messages from history")
        else:
            # No history - just add current message
            messages.append({"role": "user", "content": request.message})
        
        tools_spec = self._build_tools_spec()
        max_iterations = 10
        
        for iteration in range(max_iterations):
            logger.info(f"Agent '{self.name}' iteration {iteration + 1}")
            
            try:
                kwargs = {
                    "model": self._model,
                    "messages": messages,
                    "api_base": self._api_base,
                    "api_key": self._api_key,
                    "temperature": 0.7,
                    "timeout": 120,  # 2 minute timeout
                }
                
                if tools_spec:
                    kwargs["tools"] = tools_spec
                    kwargs["tool_choice"] = "auto"
                
                response = await litellm.acompletion(**kwargs)
                choice = response.choices[0]
                message = choice.message
                
                # Add assistant message to history
                messages.append(message.model_dump())
                
                # Check for tool calls
                if message.tool_calls:
                    for tool_call in message.tool_calls:
                        func = tool_call.function
                        try:
                            args = json.loads(func.arguments) if func.arguments else {}
                        except json.JSONDecodeError:
                            args = {}
                        
                        # Execute tool and yield events
                        tool_output = ""
                        async for event in self._execute_tool(func.name, args):
                            yield event
                            if isinstance(event, ToolInvocation):
                                tool_output = event.output
                            elif isinstance(event, TextContent):
                                tool_output += event.text
                        
                        # Add tool result to messages
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": tool_output[:4000],  # Truncate long outputs
                        })
                    
                    # Continue loop to get next response
                    continue
                
                # No tool calls - output the response
                if message.content:
                    yield TextContent(text=message.content)
                
                # Check finish reason
                if choice.finish_reason == "stop":
                    break
                    
            except Exception as e:
                logger.exception(f"Agent '{self.name}' error")
                yield TextContent(text=f"\nError: {str(e)}\n")
                break
        
        logger.info(f"Agent '{self.name}' completed")
