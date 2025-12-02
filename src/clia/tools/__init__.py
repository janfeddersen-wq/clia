"""
Tool system for CLIA.

This module provides a plugin-based tool system with:

- Tool registry with auto-discovery
- Metadata and schema definitions
- Approval workflow integration
- Built-in tools (file ops, shell, search)

Tools are the primary way for the agent to interact with the
file system, execute commands, and perform other actions.

Example:
    >>> registry = ToolRegistry(config, approval_config)
    >>> await registry.discover()
    >>> tool = registry.get("read_file")
    >>> result = await tool.execute(path="/path/to/file")
"""

from __future__ import annotations

__all__ = [
    "ToolRegistry",
    "ToolMetadata",
    "Tool",
    "ApprovalGate",
]


def __getattr__(name: str) -> object:
    """Lazy import of tool components."""
    if name == "ToolRegistry":
        from clia.tools.registry import ToolRegistry

        return ToolRegistry
    if name == "ToolMetadata":
        from clia.tools.metadata import ToolMetadata

        return ToolMetadata
    if name == "Tool":
        from clia.tools.metadata import Tool

        return Tool
    if name == "ApprovalGate":
        from clia.tools.approval.gate import ApprovalGate

        return ApprovalGate
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
