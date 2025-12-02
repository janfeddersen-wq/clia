"""
YAML configuration loading.

This module handles loading configuration from YAML files with:

- Environment variable expansion (${VAR} syntax)
- Multiple file merging (defaults, user, local)
- Validation via Pydantic models
- Error reporting with line numbers

Example:
    >>> loader = ConfigLoader()
    >>> config = await loader.load(Path("config.yaml"))
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml

from clia.config.models import Config

__all__ = [
    "ConfigLoader",
    "ConfigLoadError",
]


class ConfigLoadError(Exception):
    """Error loading configuration.

    Attributes:
        path: Path to the configuration file.
        line: Line number where error occurred (if known).
    """

    def __init__(
        self,
        message: str,
        path: Path | None = None,
        line: int | None = None,
    ) -> None:
        """Initialize config load error.

        Args:
            message: Error message.
            path: Path to config file.
            line: Line number.
        """
        full_message = message
        if path:
            full_message = f"{path}: {message}"
        if line:
            full_message = f"{full_message} (line {line})"

        super().__init__(full_message)
        self.path = path
        self.line = line


class ConfigLoader:
    """Loads and merges configuration from YAML files.

    The loader searches for configuration in the following order:
    1. Package defaults (bundled with clia)
    2. User config (~/.config/clia/config.yaml)
    3. Local config (./clia.yaml)
    4. Explicit path (if provided)

    Attributes:
        search_paths: List of paths to search for config.

    Example:
        >>> loader = ConfigLoader()
        >>> config = await loader.load()
        >>> print(config.provider.model)
    """

    # Pattern for environment variable expansion
    _ENV_PATTERN = re.compile(r"\$\{([A-Z_][A-Z0-9_]*)(?::([^}]*))?\}")

    def __init__(self) -> None:
        """Initialize the config loader."""
        self._search_paths: list[Path] = [
            Path(__file__).parent.parent.parent.parent.parent / "config" / "default.yaml",
            Path.home() / ".clia" / "config.yaml",
            Path.cwd() / "clia.yaml",
        ]

    @property
    def search_paths(self) -> list[Path]:
        """Get config search paths."""
        return self._search_paths.copy()

    async def load(self, explicit_path: Path | None = None) -> Config:
        """Load configuration from files.

        Args:
            explicit_path: Explicit path to load (overrides search).

        Returns:
            Loaded and validated Config.

        Raises:
            ConfigLoadError: If configuration cannot be loaded.
        """
        # Start with defaults
        merged_data: dict[str, Any] = {}

        # Load from search paths
        for path in self._search_paths:
            if path.exists():
                data = await self._load_file(path)
                merged_data = self._deep_merge(merged_data, data)

        # Load explicit path if provided
        if explicit_path is not None:
            if not explicit_path.exists():
                raise ConfigLoadError(
                    f"Configuration file not found: {explicit_path}",
                    path=explicit_path,
                )
            data = await self._load_file(explicit_path)
            merged_data = self._deep_merge(merged_data, data)

        # Expand environment variables
        merged_data = self._expand_env_vars(merged_data)

        # Validate and return
        try:
            return Config.model_validate(merged_data)
        except Exception as e:
            raise ConfigLoadError(f"Invalid configuration: {e}") from e

    async def _load_file(self, path: Path) -> dict[str, Any]:
        """Load a single YAML file.

        Args:
            path: Path to the YAML file.

        Returns:
            Parsed YAML data.

        Raises:
            ConfigLoadError: If file cannot be loaded or parsed.
        """
        try:
            content = path.read_text(encoding="utf-8")
            data = yaml.safe_load(content)
            return data if data is not None else {}
        except yaml.YAMLError as e:
            line = getattr(e, "problem_mark", None)
            line_num = line.line + 1 if line else None
            raise ConfigLoadError(
                f"YAML parse error: {e}",
                path=path,
                line=line_num,
            ) from e
        except OSError as e:
            raise ConfigLoadError(
                f"Cannot read file: {e}",
                path=path,
            ) from e

    def _deep_merge(
        self,
        base: dict[str, Any],
        override: dict[str, Any],
    ) -> dict[str, Any]:
        """Deep merge two dictionaries.

        Args:
            base: Base dictionary.
            override: Override dictionary.

        Returns:
            Merged dictionary.
        """
        result = base.copy()
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        return result

    def _expand_env_vars(self, data: Any) -> Any:
        """Recursively expand environment variables.

        Supports ${VAR} and ${VAR:default} syntax.

        Args:
            data: Data to expand.

        Returns:
            Data with environment variables expanded.
        """
        if isinstance(data, dict):
            return {k: self._expand_env_vars(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [self._expand_env_vars(item) for item in data]
        elif isinstance(data, str):
            return self._expand_string(data)
        else:
            return data

    def _expand_string(self, value: str) -> str:
        """Expand environment variables in a string.

        Args:
            value: String to expand.

        Returns:
            Expanded string.
        """

        def replacer(match: re.Match[str]) -> str:
            var_name = match.group(1)
            default = match.group(2)
            return os.environ.get(var_name, default if default is not None else "")

        return self._ENV_PATTERN.sub(replacer, value)

    async def reload(self, current: Config, explicit_path: Path | None = None) -> Config:
        """Reload configuration, returning changes.

        Args:
            current: Current configuration.
            explicit_path: Explicit path to load.

        Returns:
            New configuration.
        """
        return await self.load(explicit_path)

    def get_changed_keys(
        self,
        old: Config,
        new: Config,
    ) -> list[str]:
        """Get list of changed configuration keys.

        Args:
            old: Old configuration.
            new: New configuration.

        Returns:
            List of changed key paths (dot-separated).
        """
        old_dict = old.model_dump()
        new_dict = new.model_dump()
        return self._find_changes(old_dict, new_dict, prefix="")

    def _find_changes(
        self,
        old: dict[str, Any],
        new: dict[str, Any],
        prefix: str,
    ) -> list[str]:
        """Recursively find changed keys.

        Args:
            old: Old dictionary.
            new: New dictionary.
            prefix: Key prefix.

        Returns:
            List of changed key paths.
        """
        changes: list[str] = []

        all_keys = set(old.keys()) | set(new.keys())
        for key in all_keys:
            full_key = f"{prefix}.{key}" if prefix else key

            if key not in old:
                changes.append(full_key)
            elif key not in new:
                changes.append(full_key)
            elif isinstance(old[key], dict) and isinstance(new[key], dict):
                changes.extend(self._find_changes(old[key], new[key], full_key))
            elif old[key] != new[key]:
                changes.append(full_key)

        return changes
