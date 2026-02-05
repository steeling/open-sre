"""Base tool implementation with common logic."""

from abc import ABC, abstractmethod
import asyncio
import shlex
from typing import Any

from .protocols import Tool, ToolCall, ToolResult


class BaseTool(ABC):
    """Abstract base class implementing common tool logic.
    
    Provides validation for read-only command enforcement and
    subprocess execution utilities.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique identifier for this tool."""
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        """Human-readable description of what this tool does."""
        ...

    @property
    @abstractmethod
    def parameters_schema(self) -> dict[str, Any]:
        """JSON Schema for the tool's parameters."""
        ...

    @property
    @abstractmethod
    def allowed_commands(self) -> set[str]:
        """Set of allowed read-only commands/subcommands."""
        ...

    @property
    @abstractmethod
    def base_command(self) -> str:
        """The base CLI command (e.g., 'kubectl', 'az')."""
        ...

    def validate_command(self, command: str) -> tuple[bool, str | None]:
        """Validate that a command is in the allowed read-only set.
        
        Args:
            command: The subcommand to validate.
            
        Returns:
            Tuple of (is_valid, error_message).
            If valid, error_message is None.
        """
        if command not in self.allowed_commands:
            return False, (
                f"Command '{command}' is not allowed. "
                f"Allowed commands: {', '.join(sorted(self.allowed_commands))}"
            )
        return True, None

    async def _run_command(
        self,
        args: list[str],
        timeout: float = 30.0,
    ) -> tuple[int, str, str]:
        """Execute a command using asyncio subprocess.
        
        Args:
            args: Command arguments (base command is prepended).
            timeout: Maximum execution time in seconds.
            
        Returns:
            Tuple of (return_code, stdout, stderr).
        """
        full_command = [self.base_command] + args
        
        try:
            process = await asyncio.create_subprocess_exec(
                *full_command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=timeout,
            )
            
            return (
                process.returncode or 0,
                stdout.decode("utf-8"),
                stderr.decode("utf-8"),
            )
        except asyncio.TimeoutError:
            process.kill()
            await process.wait()
            return -1, "", f"Command timed out after {timeout} seconds"
        except FileNotFoundError:
            return -1, "", f"Command '{self.base_command}' not found"
        except Exception as e:
            return -1, "", f"Error executing command: {str(e)}"

    @abstractmethod
    async def execute(self, call: ToolCall) -> ToolResult:
        """Execute the tool with the given call.
        
        Args:
            call: The tool call containing arguments.
            
        Returns:
            ToolResult with success status and output.
        """
        ...
