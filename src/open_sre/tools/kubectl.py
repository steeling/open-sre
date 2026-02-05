"""kubectl tool for Kubernetes cluster inspection."""

import shlex
from typing import Any

from .base import BaseTool
from .protocols import ToolCall, ToolResult


class KubectlTool(BaseTool):
    """Read-only kubectl tool for Kubernetes cluster inspection.
    
    Only allows safe, read-only commands that cannot modify cluster state.
    """

    ALLOWED_COMMANDS: set[str] = {"get", "describe", "logs", "top", "explain"}

    @property
    def name(self) -> str:
        return "kubectl"

    @property
    def description(self) -> str:
        return (
            "Execute read-only kubectl commands against a Kubernetes cluster. "
            "Supports: get, describe, logs, top, explain."
        )

    @property
    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": (
                        "The kubectl subcommand to run. "
                        f"Must be one of: {', '.join(sorted(self.ALLOWED_COMMANDS))}"
                    ),
                    "enum": list(sorted(self.ALLOWED_COMMANDS)),
                },
                "args": {
                    "type": "string",
                    "description": (
                        "Additional arguments for the kubectl command. "
                        "Example: 'pods -n kube-system' or 'pod my-pod -o yaml'"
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
        return "kubectl"

    async def execute(self, call: ToolCall) -> ToolResult:
        """Execute a kubectl command.
        
        Args:
            call: ToolCall with 'command' and optional 'args' arguments.
            
        Returns:
            ToolResult with command output or error.
        """
        command = call.arguments.get("command", "")
        args_str = call.arguments.get("args", "")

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
