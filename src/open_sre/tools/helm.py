"""Helm CLI tool for Helm release inspection."""

import shlex
from typing import Any

from .base import BaseTool
from .protocols import ToolCall, ToolResult


class HelmTool(BaseTool):
    """Read-only Helm tool for inspecting Helm releases.
    
    Only allows safe, read-only commands that cannot modify releases.
    """

    ALLOWED_COMMANDS: set[str] = {"list", "status", "get", "history", "show"}

    @property
    def name(self) -> str:
        return "helm"

    @property
    def description(self) -> str:
        return (
            "Execute read-only Helm commands to inspect releases. "
            "Supports: list, status, get, history, show."
        )

    @property
    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": (
                        "The helm subcommand to run. "
                        f"Must be one of: {', '.join(sorted(self.ALLOWED_COMMANDS))}"
                    ),
                    "enum": list(sorted(self.ALLOWED_COMMANDS)),
                },
                "args": {
                    "type": "string",
                    "description": (
                        "Additional arguments for the helm command. "
                        "Example: 'my-release' or 'values my-release'"
                    ),
                },
                "namespace": {
                    "type": "string",
                    "description": (
                        "Kubernetes namespace to query. "
                        "Optional - if not specified, uses the default namespace."
                    ),
                },
            },
            "required": ["command"],
        }

    @property
    def allowed_commands(self) -> set[str]:
        return self.ALLOWED_COMMANDS

    @property
    def base_command(self) -> str:
        return "helm"

    async def execute(self, call: ToolCall) -> ToolResult:
        """Execute a helm command.
        
        Args:
            call: ToolCall with 'command', optional 'args', and optional 'namespace'.
            
        Returns:
            ToolResult with command output or error.
        """
        command = call.arguments.get("command", "")
        args_str = call.arguments.get("args", "")
        namespace = call.arguments.get("namespace", "")

        # Validate the command is allowed
        is_valid, error = self.validate_command(command)
        if not is_valid:
            return ToolResult(
                success=False,
                output="",
                error=error,
            )

        # Build the command arguments
        cmd_args = [command]
        
        if args_str:
            # Parse additional arguments safely
            try:
                cmd_args.extend(shlex.split(args_str))
            except ValueError as e:
                return ToolResult(
                    success=False,
                    output="",
                    error=f"Invalid arguments: {str(e)}",
                )

        # Add namespace if specified
        if namespace:
            cmd_args.extend(["--namespace", namespace])

        # Execute the command
        return_code, stdout, stderr = await self._run_command(cmd_args)

        if return_code != 0:
            return ToolResult(
                success=False,
                output=stdout,
                error=stderr or f"Command failed with return code {return_code}",
            )

        return ToolResult(
            success=True,
            output=stdout,
            error=None,
        )
