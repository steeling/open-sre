"""Tool registry implementation."""

from .protocols import Tool, ToolRegistry
from open_sre.core.errors import ToolNotFoundError


class ToolRegistryImpl:
    """Implementation of the ToolRegistry protocol.
    
    Stores tools in a dictionary indexed by name for efficient lookup.
    """

    def __init__(self, tools: list[Tool]) -> None:
        """Initialize the registry with a list of tools.
        
        Args:
            tools: List of Tool instances to register.
            
        Raises:
            ValueError: If duplicate tool names are provided.
        """
        self._tools: dict[str, Tool] = {}
        
        for tool in tools:
            if tool.name in self._tools:
                raise ValueError(f"Duplicate tool name: {tool.name}")
            self._tools[tool.name] = tool

    def get(self, name: str) -> Tool:
        """Get a tool by name.
        
        Args:
            name: The unique name of the tool.
            
        Returns:
            The Tool instance.
            
        Raises:
            ToolNotFoundError: If no tool with the given name exists.
        """
        if name not in self._tools:
            raise ToolNotFoundError(name)
        return self._tools[name]

    def get_many(self, names: list[str]) -> list[Tool]:
        """Get multiple tools by name.
        
        Args:
            names: List of tool names to retrieve.
            
        Returns:
            List of Tool instances in the same order as names.
            
        Raises:
            ToolNotFoundError: If any tool name is not found.
        """
        tools = []
        for name in names:
            tools.append(self.get(name))
        return tools

    def list_all(self) -> list[Tool]:
        """List all registered tools.
        
        Returns:
            List of all Tool instances.
        """
        return list(self._tools.values())

    def __contains__(self, name: str) -> bool:
        """Check if a tool is registered.
        
        Args:
            name: The tool name to check.
            
        Returns:
            True if the tool exists, False otherwise.
        """
        return name in self._tools

    def __len__(self) -> int:
        """Return the number of registered tools."""
        return len(self._tools)
