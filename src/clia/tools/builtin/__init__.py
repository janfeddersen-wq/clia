"""
Built-in tools for CLIA.

This module provides the core built-in tools:

- File operations (read, write, list, delete)
- Shell execution
- Code search (grep, find)

These tools are always available and provide the foundation
for the agent's capabilities.
"""

from __future__ import annotations

__all__ = [
    # File operations
    "ReadFileTool",
    "WriteFileTool",
    "ListFilesTool",
    "DeleteFileTool",
    # Shell
    "ShellExecuteTool",
    # Search
    "GrepTool",
    "FindFilesTool",
]


def __getattr__(name: str) -> object:
    """Lazy import of built-in tools."""
    if name in ("ReadFileTool", "WriteFileTool", "ListFilesTool", "DeleteFileTool"):
        from clia.tools.builtin import file_ops

        return getattr(file_ops, name)
    if name == "ShellExecuteTool":
        from clia.tools.builtin.shell import ShellExecuteTool

        return ShellExecuteTool
    if name in ("GrepTool", "FindFilesTool"):
        from clia.tools.builtin import search

        return getattr(search, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
