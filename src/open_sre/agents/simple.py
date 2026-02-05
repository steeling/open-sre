"""Simple single-purpose agent implementation using LangGraph."""

import json
from collections.abc import AsyncIterator
from typing import Annotated, TypedDict

from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages

from open_sre.agents.base import BaseAgent
from open_sre.config.schemas import AgentConfig
from open_sre.core.types import AgentEvent, AgentRequest, TextContent, ToolInvocation
from open_sre.llm.protocols import (
    LLMProvider,
    LLMRequest,
    Message,
    ToolDefinition,
)
from open_sre.tools.protocols import Tool, ToolCall


class AgentState(TypedDict):
    """State for the simple agent graph."""

    messages: Annotated[list[Message], add_messages]
    events: list[AgentEvent]
    done: bool


class SimpleAgent(BaseAgent):
    """Simple single-purpose agent using LangGraph.

    Implements a basic tool-calling loop suitable for focused sub-agents
    like pod-diagnostics. Uses LangGraph for state management and flow control.
    """

    def __init__(
        self,
        config: AgentConfig,
        llm_provider: LLMProvider,
        tools: list[Tool],
    ) -> None:
        """Initialize the simple agent.

        Args:
            config: Agent configuration loaded from YAML.
            llm_provider: LLM provider for completions.
            tools: List of tools available to this agent.
        """
        super().__init__(config, llm_provider, tools)
        self._graph = self._build_graph()

    def _build_graph(self) -> StateGraph:
        """Build the LangGraph state graph for the agent loop.

        Returns:
            StateGraph: The compiled agent graph.
        """
        graph = StateGraph(AgentState)

        # Add nodes
        graph.add_node("agent", self._agent_node)
        graph.add_node("tools", self._tools_node)

        # Set entry point
        graph.set_entry_point("agent")

        # Add conditional edges
        graph.add_conditional_edges(
            "agent",
            self._should_continue,
            {
                "continue": "tools",
                "end": END,
            },
        )
        graph.add_edge("tools", "agent")

        return graph.compile()

    def _get_tool_definitions(self) -> tuple[ToolDefinition, ...]:
        """Convert tools to LLM tool definitions.

        Returns:
            Tuple of ToolDefinition objects for the LLM.
        """
        return tuple(
            ToolDefinition(
                name=tool.name,
                description=tool.description,
                parameters=tool.parameters_schema,
            )
            for tool in self._tools
        )

    async def _agent_node(self, state: AgentState) -> dict:
        """LLM agent node that decides next action.

        Args:
            state: Current agent state.

        Returns:
            Updated state dict with new messages and events.
        """
        messages = state["messages"]
        events = list(state.get("events", []))

        request = LLMRequest(
            model=self._config.model,
            messages=tuple(messages),
            tools=self._get_tool_definitions() if self._tools else None,
        )

        response = await self._llm_provider.complete(request)

        # Create assistant message
        if response.tool_calls:
            # Build content with tool call info
            content = response.content or ""
            assistant_msg = Message(role="assistant", content=content)
        else:
            content = response.content or ""
            assistant_msg = Message(role="assistant", content=content)
            if content:
                events.append(TextContent(text=content))

        new_messages = [assistant_msg]

        # Track tool calls for processing
        return {
            "messages": new_messages,
            "events": events,
            "done": not response.tool_calls,
            "_tool_calls": response.tool_calls,
        }

    async def _tools_node(self, state: AgentState) -> dict:
        """Execute tool calls from the LLM.

        Args:
            state: Current agent state.

        Returns:
            Updated state dict with tool results.
        """
        tool_calls = state.get("_tool_calls", ())
        events = list(state.get("events", []))
        new_messages = []

        for tool_call in tool_calls:
            tool = self._tools_by_name.get(tool_call.name)
            if not tool:
                result_content = f"Error: Tool '{tool_call.name}' not found"
            else:
                try:
                    args = json.loads(tool_call.arguments)
                except json.JSONDecodeError:
                    args = {}

                call = ToolCall(name=tool_call.name, arguments=args)
                result = await tool.execute(call)
                result_content = result.output if result.success else f"Error: {result.error}"

                # Record the tool invocation
                events.append(
                    ToolInvocation(
                        tool_name=tool_call.name,
                        input=tool_call.arguments,
                        output=result_content,
                    )
                )

            # Add tool result message
            new_messages.append(
                Message(
                    role="tool",
                    content=result_content,
                    tool_call_id=tool_call.id,
                )
            )

        return {
            "messages": new_messages,
            "events": events,
        }

    def _should_continue(self, state: AgentState) -> str:
        """Determine if the agent should continue or end.

        Args:
            state: Current agent state.

        Returns:
            "continue" to process tools, "end" to finish.
        """
        if state.get("done", False):
            return "end"
        return "continue"

    async def run(self, request: AgentRequest) -> AsyncIterator[AgentEvent]:
        """Execute the agent with the given request.

        Args:
            request: The agent request containing the prompt.

        Yields:
            AgentEvent: Events produced during agent execution.
        """
        # Build initial state with system prompt and user message
        initial_messages = [
            Message(role="system", content=self._config.system_prompt),
            Message(role="user", content=request.message),
        ]

        initial_state: AgentState = {
            "messages": initial_messages,
            "events": [],
            "done": False,
        }

        # Run the graph and collect events
        final_state = await self._graph.ainvoke(initial_state)

        # Yield all collected events
        for event in final_state.get("events", []):
            yield event
