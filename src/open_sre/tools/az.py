"""Azure CLI tool for AKS cluster inspection."""

import shlex
from typing import Any

from .base import BaseTool
from .protocols import ToolCall, ToolResult


class AzTool(BaseTool):
    """Read-only Azure CLI tool for AKS cluster inspection.
    
    Only allows safe, read-only commands that cannot modify Azure resources.
    """

    # Allowed az aks subcommands (read-only operations)
    ALLOWED_COMMANDS: set[str] = {
        "show",
        "list",
        "get-credentials",  # Read-only: fetches kubeconfig
        "get-upgrades",
        "get-versions",
        "nodepool list",
        "nodepool show",
    }

    @property
    def name(self) -> str:
        return "az"

    @property
    def description(self) -> str:
        return (
            "Execute read-only Azure CLI commands for AKS cluster inspection. "
            "Supports: show, list, get-credentials, get-upgrades, get-versions, "
            "nodepool list, nodepool show."
        )

    @property
    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": (
                        "The az aks subcommand to run. "
                        f"Must be one of: {', '.join(sorted(self.ALLOWED_COMMANDS))}"
                    ),
                },
                "args": {
                    "type": "string",
                    "description": (
                        "Additional arguments for the az aks command. "
                        "Example: '--resource-group myRG --name myCluster'"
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
        return "az"

    def validate_command(self, command: str) -> tuple[bool, str | None]:
        """Validate that a command is in the allowed read-only set.
        
        Handles both simple commands (show, list) and compound commands
        (nodepool list, nodepool show).
        
        Args:
            command: The subcommand to validate.
            
        Returns:
            Tuple of (is_valid, error_message).
        """
        if command not in self.allowed_commands:
            return False, (
                f"Command '{command}' is not allowed. "
                f"Allowed commands: {', '.join(sorted(self.allowed_commands))}"
            )
        return True, None

    async def execute(self, call: ToolCall) -> ToolResult:
        """Execute an az aks command.
        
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
        # All commands go through 'az aks'
        cmd_args = ["aks"]
        
        # Add the subcommand (may be compound like "nodepool list")
        cmd_args.extend(command.split())
        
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
