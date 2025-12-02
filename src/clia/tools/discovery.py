"""
Auto-discovery of tool plugins.

This module provides utilities for discovering and loading tool
plugins from directories.

Plugins are Python modules that export a `get_tools()` function
returning a list of Tool instances.

Example plugin structure:
    plugins/
    └── my_tool.py
        def get_tools() -> list[Tool]:
            return [MyCustomTool()]
"""

from __future__ import annotations

import importlib.util
import logging
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from clia.tools.metadata import Tool

__all__ = ["discover_plugins", "load_plugin_module"]

logger = logging.getLogger(__name__)


async def discover_plugins(directory: Path) -> list[Tool]:
    """Discover tool plugins in a directory.

    Scans the directory for Python files and loads tools from each.

    Args:
        directory: Directory to scan.

    Returns:
        List of discovered tools.
    """
    tools: list[Tool] = []

    if not directory.exists():
        return tools

    for path in directory.glob("*.py"):
        if path.name.startswith("_"):
            continue

        try:
            plugin_tools = await load_plugin_module(path)
            tools.extend(plugin_tools)
            logger.debug(f"Loaded {len(plugin_tools)} tools from {path}")
        except Exception as e:
            logger.warning(f"Failed to load plugin {path}: {e}")

    return tools


async def load_plugin_module(path: Path) -> list[Tool]:
    """Load tools from a plugin module.

    The module must export a `get_tools()` function that returns
    a list of Tool instances.

    Args:
        path: Path to the plugin module.

    Returns:
        List of tools from the plugin.

    Raises:
        ImportError: If the module cannot be loaded.
        AttributeError: If the module doesn't export get_tools().
    """
    # Load the module
    spec = importlib.util.spec_from_file_location(path.stem, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load module from {path}")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    # Get tools
    if not hasattr(module, "get_tools"):
        raise AttributeError(f"Plugin {path} must export get_tools()")

    get_tools = getattr(module, "get_tools")
    tools = get_tools()

    # Validate
    from clia.tools.metadata import Tool

    for tool in tools:
        if not isinstance(tool, Tool):
            raise TypeError(f"Plugin {path} returned invalid tool: {tool}")

    return tools
