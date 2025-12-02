"""
Code search tools.

This module provides tools for searching code:

- GrepTool: Search file contents
- FindFilesTool: Find files by name pattern
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from clia.tools.metadata import (
    Tool,
    ToolMetadata,
    ToolParameter,
    ToolResult,
    ParameterType,
    RiskLevel,
)
from clia.tools.builtin.file_ops import PathValidator

# Use the path validator to prevent path traversal attacks
_path_validator = PathValidator()

__all__ = ["GrepTool", "FindFilesTool"]


class GrepTool(Tool):
    """Search for patterns in files."""

    @property
    def metadata(self) -> ToolMetadata:
        """Get tool metadata."""
        return ToolMetadata(
            name="grep",
            description="Search for a pattern in files using grep/ripgrep.",
            parameters=(
                ToolParameter(
                    name="pattern",
                    type=ParameterType.STRING,
                    description="Search pattern (regex).",
                    required=True,
                ),
                ToolParameter(
                    name="path",
                    type=ParameterType.STRING,
                    description="Directory or file to search.",
                    required=False,
                    default=".",
                ),
                ToolParameter(
                    name="recursive",
                    type=ParameterType.BOOLEAN,
                    description="Search recursively.",
                    required=False,
                    default=True,
                ),
                ToolParameter(
                    name="ignore_case",
                    type=ParameterType.BOOLEAN,
                    description="Case-insensitive search.",
                    required=False,
                    default=False,
                ),
                ToolParameter(
                    name="max_results",
                    type=ParameterType.INTEGER,
                    description="Maximum number of results.",
                    required=False,
                    default=100,
                ),
            ),
            risk_level=RiskLevel.NONE,
            category="search",
            tags=("search", "grep", "find"),
            returns="List of matching lines with file paths.",
        )

    async def execute(
        self,
        pattern: str,
        path: str = ".",
        recursive: bool = True,
        ignore_case: bool = False,
        max_results: int = 100,
        **kwargs: Any,
    ) -> ToolResult:
        """Execute the grep search.

        Args:
            pattern: Search pattern.
            path: Path to search.
            recursive: Search recursively.
            ignore_case: Case-insensitive.
            max_results: Max results.
            **kwargs: Additional arguments (ignored).

        Returns:
            ToolResult with matches.
        """
        try:
            try:
                search_path = _path_validator.validate(path)
            except PermissionError as e:
                return ToolResult.fail(str(e))

            if not search_path.exists():
                return ToolResult.fail(f"Path not found: {path}")

            # Try ripgrep first, fall back to grep
            use_rg = await self._check_rg_available()

            if use_rg:
                cmd = ["rg", "--json", f"--max-count={max_results}"]
                if ignore_case:
                    cmd.append("--ignore-case")
                if not recursive:
                    cmd.append("--max-depth=1")
                cmd.extend([pattern, str(search_path)])
            else:
                cmd = ["grep", "-n"]
                if recursive:
                    cmd.append("-r")
                if ignore_case:
                    cmd.append("-i")
                cmd.extend([pattern, str(search_path)])

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=30,
            )

            output = stdout.decode("utf-8", errors="replace")

            # Parse results
            matches = []
            for line in output.strip().split("\n"):
                if line:
                    matches.append(line)
                if len(matches) >= max_results:
                    break

            return ToolResult.ok(
                matches,
                pattern=pattern,
                count=len(matches),
                truncated=len(matches) >= max_results,
            )

        except asyncio.TimeoutError:
            return ToolResult.fail("Search timed out")
        except Exception as e:
            return ToolResult.fail(f"Error searching: {e}")

    async def _check_rg_available(self) -> bool:
        """Check if ripgrep is available."""
        try:
            process = await asyncio.create_subprocess_exec(
                "rg", "--version",
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await process.wait()
            return process.returncode == 0
        except FileNotFoundError:
            return False


class FindFilesTool(Tool):
    """Find files by name pattern."""

    @property
    def metadata(self) -> ToolMetadata:
        """Get tool metadata."""
        return ToolMetadata(
            name="find_files",
            description="Find files matching a name pattern.",
            parameters=(
                ToolParameter(
                    name="pattern",
                    type=ParameterType.STRING,
                    description="File name pattern (glob).",
                    required=True,
                ),
                ToolParameter(
                    name="path",
                    type=ParameterType.STRING,
                    description="Directory to search.",
                    required=False,
                    default=".",
                ),
                ToolParameter(
                    name="max_results",
                    type=ParameterType.INTEGER,
                    description="Maximum number of results.",
                    required=False,
                    default=100,
                ),
            ),
            risk_level=RiskLevel.NONE,
            category="search",
            tags=("search", "find", "files"),
            returns="List of matching file paths.",
        )

    async def execute(
        self,
        pattern: str,
        path: str = ".",
        max_results: int = 100,
        **kwargs: Any,
    ) -> ToolResult:
        """Execute the find files operation.

        Args:
            pattern: File name pattern.
            path: Directory to search.
            max_results: Max results.
            **kwargs: Additional arguments (ignored).

        Returns:
            ToolResult with file list.
        """
        try:
            try:
                search_path = _path_validator.validate(path)
            except PermissionError as e:
                return ToolResult.fail(str(e))

            if not search_path.exists():
                return ToolResult.fail(f"Path not found: {path}")

            if not search_path.is_dir():
                return ToolResult.fail(f"Not a directory: {path}")

            # Use glob for matching
            matches = []
            for file_path in search_path.rglob(pattern):
                matches.append(str(file_path.relative_to(search_path)))
                if len(matches) >= max_results:
                    break

            return ToolResult.ok(
                matches,
                pattern=pattern,
                count=len(matches),
                truncated=len(matches) >= max_results,
            )

        except Exception as e:
            return ToolResult.fail(f"Error finding files: {e}")
