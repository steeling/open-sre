"""YAML loader for agent configurations."""

from pathlib import Path

import yaml
from pydantic import ValidationError

from open_sre.config.schemas import AgentConfig


class AgentConfigError(Exception):
    """Raised when agent configuration is invalid."""

    def __init__(self, path: Path, message: str) -> None:
        self.path = path
        super().__init__(f"Invalid agent config at {path}: {message}")


def load_agent_config(path: Path) -> AgentConfig:
    """Load an agent configuration from a YAML file.

    Args:
        path: Path to the YAML configuration file.

    Returns:
        AgentConfig: Validated agent configuration.

    Raises:
        AgentConfigError: If the file cannot be read or validated.
    """
    try:
        with path.open() as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as e:
        raise AgentConfigError(path, f"YAML parse error: {e}") from e
    except OSError as e:
        raise AgentConfigError(path, f"Cannot read file: {e}") from e

    if not isinstance(data, dict):
        raise AgentConfigError(path, "Expected a YAML mapping at root level")

    try:
        return AgentConfig(**data)
    except ValidationError as e:
        raise AgentConfigError(path, str(e)) from e


def load_all_agents(directory: Path) -> list[AgentConfig]:
    """Load all agent configurations from a directory.

    Searches for .yaml and .yml files in the given directory.

    Args:
        directory: Path to the directory containing agent YAML files.

    Returns:
        list[AgentConfig]: List of validated agent configurations.

    Raises:
        AgentConfigError: If any configuration is invalid.
    """
    if not directory.is_dir():
        raise AgentConfigError(directory, "Not a directory")

    configs: list[AgentConfig] = []
    for pattern in ("*.yaml", "*.yml"):
        for path in directory.glob(pattern):
            configs.append(load_agent_config(path))

    return configs
