"""Prometheus query tool for metrics inspection."""

from typing import Any

import httpx

from .base import BaseTool
from .protocols import ToolCall, ToolResult


class PrometheusTool(BaseTool):
    """Prometheus query tool for executing PromQL queries.
    
    Supports instant queries and range queries against a Prometheus HTTP API.
    """

    ALLOWED_COMMANDS: set[str] = {"query", "query_range"}

    def __init__(self, prometheus_url: str) -> None:
        """Initialize the Prometheus tool.
        
        Args:
            prometheus_url: Base URL of the Prometheus server (e.g., 'http://localhost:9090').
        """
        self._prometheus_url = prometheus_url.rstrip("/")

    @property
    def name(self) -> str:
        return "prometheus"

    @property
    def description(self) -> str:
        return (
            "Execute PromQL queries against Prometheus. "
            "Supports: query (instant query), query_range (range query over time)."
        )

    @property
    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": (
                        "The type of query to execute. "
                        "'query' for instant queries, 'query_range' for range queries."
                    ),
                    "enum": ["query", "query_range"],
                },
                "query": {
                    "type": "string",
                    "description": (
                        "The PromQL query expression. "
                        "Example: 'up{job=\"prometheus\"}' or 'rate(http_requests_total[5m])'"
                    ),
                },
                "start": {
                    "type": "string",
                    "description": (
                        "Start time for range queries. "
                        "RFC3339 format or Unix timestamp. Required for query_range."
                    ),
                },
                "end": {
                    "type": "string",
                    "description": (
                        "End time for range queries. "
                        "RFC3339 format or Unix timestamp. Required for query_range."
                    ),
                },
                "step": {
                    "type": "string",
                    "description": (
                        "Query resolution step width for range queries. "
                        "Duration format (e.g., '15s', '1m'). Required for query_range."
                    ),
                },
            },
            "required": ["command", "query"],
        }

    @property
    def allowed_commands(self) -> set[str]:
        return self.ALLOWED_COMMANDS

    @property
    def base_command(self) -> str:
        # Not used for HTTP-based tool, but required by BaseTool
        return "prometheus"

    async def execute(self, call: ToolCall) -> ToolResult:
        """Execute a Prometheus query.
        
        Args:
            call: ToolCall with 'command', 'query', and optional time parameters.
            
        Returns:
            ToolResult with query results or error.
        """
        command = call.arguments.get("command", "")
        query = call.arguments.get("query", "")

        # Validate the command is allowed
        is_valid, error = self.validate_command(command)
        if not is_valid:
            return ToolResult(
                success=False,
                output="",
                error=error,
            )

        if not query:
            return ToolResult(
                success=False,
                output="",
                error="Query parameter is required",
            )

        try:
            if command == "query":
                return await self._execute_instant_query(query)
            elif command == "query_range":
                start = call.arguments.get("start", "")
                end = call.arguments.get("end", "")
                step = call.arguments.get("step", "")
                return await self._execute_range_query(query, start, end, step)
            else:
                return ToolResult(
                    success=False,
                    output="",
                    error=f"Unknown command: {command}",
                )
        except httpx.TimeoutException:
            return ToolResult(
                success=False,
                output="",
                error="Request timed out",
            )
        except httpx.RequestError as e:
            return ToolResult(
                success=False,
                output="",
                error=f"Request failed: {str(e)}",
            )
        except Exception as e:
            return ToolResult(
                success=False,
                output="",
                error=f"Error executing query: {str(e)}",
            )

    async def _execute_instant_query(self, query: str) -> ToolResult:
        """Execute an instant query.
        
        Args:
            query: The PromQL query expression.
            
        Returns:
            ToolResult with query results.
        """
        url = f"{self._prometheus_url}/api/v1/query"
        params = {"query": query}

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url, params=params)
            
            if response.status_code != 200:
                return ToolResult(
                    success=False,
                    output="",
                    error=f"Prometheus returned status {response.status_code}: {response.text}",
                )

            data = response.json()
            
            if data.get("status") != "success":
                error_type = data.get("errorType", "unknown")
                error_msg = data.get("error", "Unknown error")
                return ToolResult(
                    success=False,
                    output="",
                    error=f"Prometheus error ({error_type}): {error_msg}",
                )

            return ToolResult(
                success=True,
                output=response.text,
                error=None,
            )

    async def _execute_range_query(
        self,
        query: str,
        start: str,
        end: str,
        step: str,
    ) -> ToolResult:
        """Execute a range query.
        
        Args:
            query: The PromQL query expression.
            start: Start time (RFC3339 or Unix timestamp).
            end: End time (RFC3339 or Unix timestamp).
            step: Query resolution step width.
            
        Returns:
            ToolResult with query results.
        """
        if not start or not end or not step:
            return ToolResult(
                success=False,
                output="",
                error="Range queries require 'start', 'end', and 'step' parameters",
            )

        url = f"{self._prometheus_url}/api/v1/query_range"
        params = {
            "query": query,
            "start": start,
            "end": end,
            "step": step,
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url, params=params)
            
            if response.status_code != 200:
                return ToolResult(
                    success=False,
                    output="",
                    error=f"Prometheus returned status {response.status_code}: {response.text}",
                )

            data = response.json()
            
            if data.get("status") != "success":
                error_type = data.get("errorType", "unknown")
                error_msg = data.get("error", "Unknown error")
                return ToolResult(
                    success=False,
                    output="",
                    error=f"Prometheus error ({error_type}): {error_msg}",
                )

            return ToolResult(
                success=True,
                output=response.text,
                error=None,
            )
