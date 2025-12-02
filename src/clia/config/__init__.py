"""
Configuration management for CLIA.

This module provides configuration handling including:

- Pydantic models for type-safe configuration
- YAML configuration file loading
- Environment variable expansion
- Hot-reload with watchdog

The configuration system supports hierarchical overrides:
1. Default configuration (bundled with package)
2. User configuration (~/.config/clia/config.yaml)
3. Local configuration (./clia.yaml)
4. Environment variables
5. Command-line arguments
"""

from __future__ import annotations

__all__ = [
    "Config",
    "ConfigLoader",
    "ConfigWatcher",
]


def __getattr__(name: str) -> object:
    """Lazy import of config components."""
    if name == "Config":
        from clia.config.models import Config

        return Config
    if name == "ConfigLoader":
        from clia.config.loader import ConfigLoader

        return ConfigLoader
    if name == "ConfigWatcher":
        from clia.config.watcher import ConfigWatcher

        return ConfigWatcher
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
