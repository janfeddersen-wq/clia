"""
File operation tools.

This module provides tools for file system operations:

- ReadFileTool: Read file contents
- WriteFileTool: Write/create files
- ListFilesTool: List directory contents
- DeleteFileTool: Delete files
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, ClassVar

from clia.tools.metadata import (
    Tool,
    ToolMetadata,
    ToolParameter,
    ToolResult,
    ParameterType,
    RiskLevel,
)

__all__ = [
    "ReadFileTool",
    "WriteFileTool",
    "ListFilesTool",
    "DeleteFileTool",
]


class PathValidator:
    """Validates file paths to prevent path traversal attacks.
    
    This validator ensures that file operations are restricted to
    allowed directories, preventing access to sensitive system files.
    
    Attributes:
        allowed_roots: List of allowed root directories.
    """
    
    # Sensitive paths that should never be accessible
    BLOCKED_PATHS: ClassVar[frozenset[str]] = frozenset({
        # System files
        "/etc/passwd",
        "/etc/shadow",
        "/etc/sudoers",
        "/etc/hosts",
        "/etc/security",
        "/root",
        "/proc",
        "/sys",
        # User credentials and secrets
        "~/.ssh",
        "~/.gnupg",
        "~/.aws",
        "~/.azure",
        "~/.config/gcloud",
        "~/.kube",
        "~/.docker",
        "~/.npmrc",
        "~/.pypirc",
        "~/.netrc",
        "~/.git-credentials",
        # History files (contain sensitive commands)
        "~/.bash_history",
        "~/.zsh_history",
        "~/.python_history",
        "~/.node_repl_history",
        # Application secrets
        "~/.config/gh",  # GitHub CLI
        "~/.config/hub",  # Hub CLI
        "~/.config/stripe",  # Stripe CLI
    })

    # Patterns for files that should be blocked
    BLOCKED_PATTERNS: ClassVar[tuple[str, ...]] = (
        ".env",
        ".env.local",
        ".env.production",
        ".env.development",
        "secrets.yaml",
        "secrets.yml",
        ".pem",
        ".key",
        "id_rsa",
        "id_ed25519",
        "id_ecdsa",
    )
    
    def __init__(
        self,
        allowed_roots: list[Path] | None = None,
        block_hidden: bool = False,
    ) -> None:
        """Initialize the path validator.
        
        Args:
            allowed_roots: Allowed root directories. If None, uses
                current working directory and user's home.
            block_hidden: Block access to hidden files/directories.
        """
        if allowed_roots is None:
            self._allowed_roots = [
                Path.cwd(),
                Path.home(),
            ]
        else:
            self._allowed_roots = allowed_roots
        self._block_hidden = block_hidden
    
    def validate(self, path: str) -> Path:
        """Validate a path and return the resolved path.
        
        Args:
            path: Path string to validate.
            
        Returns:
            Resolved Path object.
            
        Raises:
            PermissionError: If path is outside allowed directories
                or matches a blocked path.
        """
        resolved = Path(path).expanduser().resolve()
        
        # Check against blocked paths
        for blocked in self.BLOCKED_PATHS:
            blocked_resolved = Path(blocked).expanduser().resolve()
            if resolved == blocked_resolved or str(resolved).startswith(str(blocked_resolved) + os.sep):
                raise PermissionError(f"Access denied: {path} is a protected path")
        
        # Check against blocked patterns
        resolved_name = resolved.name
        for pattern in self.BLOCKED_PATTERNS:
            if resolved_name == pattern or resolved_name.endswith(pattern):
                raise PermissionError(f"Access denied: {path} matches blocked pattern '{pattern}'")
        
        # Check if path is within allowed directories
        for root in self._allowed_roots:
            root_resolved = root.resolve()
            try:
                resolved.relative_to(root_resolved)
                
                # Check for hidden files if blocking is enabled
                if self._block_hidden:
                    for part in resolved.parts:
                        if part.startswith(".") and part not in (".", ".."):
                            raise PermissionError(f"Access denied: {path} is a hidden path")
                
                return resolved
            except ValueError:
                continue
        
        raise PermissionError(
            f"Access denied: {path} is outside allowed directories. "
            f"Allowed: {[str(r) for r in self._allowed_roots]}"
        )


# Create a default validator instance
_default_validator = PathValidator()


class ReadFileTool(Tool):
    """Read the contents of a file."""

    @property
    def metadata(self) -> ToolMetadata:
        """Get tool metadata."""
        return ToolMetadata(
            name="read_file",
            description="Read the contents of a file at the specified path.",
            parameters=(
                ToolParameter(
                    name="path",
                    type=ParameterType.STRING,
                    description="Path to the file to read.",
                    required=True,
                ),
                ToolParameter(
                    name="start_line",
                    type=ParameterType.INTEGER,
                    description="Starting line number (1-indexed). Optional.",
                    required=False,
                ),
                ToolParameter(
                    name="num_lines",
                    type=ParameterType.INTEGER,
                    description="Number of lines to read. Optional.",
                    required=False,
                ),
            ),
            risk_level=RiskLevel.NONE,
            category="file",
            tags=("file", "read"),
            examples=(
                'read_file(path="/path/to/file.py")',
                'read_file(path="src/main.py", start_line=10, num_lines=20)',
            ),
            returns="File contents as a string.",
        )

    async def execute(
        self,
        path: str,
        start_line: int | None = None,
        num_lines: int | None = None,
        **kwargs: Any,
    ) -> ToolResult:
        """Execute the read file operation.

        Args:
            path: Path to the file.
            start_line: Optional starting line.
            num_lines: Optional number of lines.
            **kwargs: Additional arguments (ignored).

        Returns:
            ToolResult with file contents.
        """
        try:
            try:
                file_path = _default_validator.validate(path)
            except PermissionError as e:
                return ToolResult.fail(str(e))

            if not file_path.exists():
                return ToolResult.fail(f"File not found: {path}")

            if not file_path.is_file():
                return ToolResult.fail(f"Not a file: {path}")

            content = file_path.read_text(encoding="utf-8")

            # Handle line selection
            if start_line is not None:
                lines = content.splitlines(keepends=True)
                start_idx = start_line - 1  # Convert to 0-indexed

                if start_idx < 0 or start_idx >= len(lines):
                    return ToolResult.fail(
                        f"Invalid start_line: {start_line} (file has {len(lines)} lines)"
                    )

                if num_lines is not None:
                    end_idx = start_idx + num_lines
                    content = "".join(lines[start_idx:end_idx])
                else:
                    content = "".join(lines[start_idx:])

            return ToolResult.ok(
                content,
                path=str(file_path),
                size=len(content),
            )

        except PermissionError:
            return ToolResult.fail(f"Permission denied: {path}")
        except UnicodeDecodeError:
            return ToolResult.fail(f"Cannot read binary file: {path}")
        except Exception as e:
            return ToolResult.fail(f"Error reading file: {e}")


class WriteFileTool(Tool):
    """Write content to a file."""

    @property
    def metadata(self) -> ToolMetadata:
        """Get tool metadata."""
        return ToolMetadata(
            name="write_file",
            description="Write content to a file. Creates the file if it doesn't exist.",
            parameters=(
                ToolParameter(
                    name="path",
                    type=ParameterType.STRING,
                    description="Path to the file to write.",
                    required=True,
                ),
                ToolParameter(
                    name="content",
                    type=ParameterType.STRING,
                    description="Content to write to the file.",
                    required=True,
                ),
                ToolParameter(
                    name="create_dirs",
                    type=ParameterType.BOOLEAN,
                    description="Create parent directories if they don't exist.",
                    required=False,
                    default=True,
                ),
            ),
            risk_level=RiskLevel.MEDIUM,
            category="file",
            tags=("file", "write", "create"),
            examples=(
                'write_file(path="output.txt", content="Hello, world!")',
            ),
            returns="Success message with file path.",
        )

    async def execute(
        self,
        path: str,
        content: str,
        create_dirs: bool = True,
        **kwargs: Any,
    ) -> ToolResult:
        """Execute the write file operation.

        Args:
            path: Path to the file.
            content: Content to write.
            create_dirs: Whether to create parent directories.
            **kwargs: Additional arguments (ignored).

        Returns:
            ToolResult with success status.
        """
        try:
            try:
                file_path = _default_validator.validate(path)
            except PermissionError as e:
                return ToolResult.fail(str(e))

            if create_dirs:
                file_path.parent.mkdir(parents=True, exist_ok=True)

            file_path.write_text(content, encoding="utf-8")

            return ToolResult.ok(
                f"Successfully wrote {len(content)} bytes to {file_path}",
                path=str(file_path),
                size=len(content),
            )

        except PermissionError:
            return ToolResult.fail(f"Permission denied: {path}")
        except Exception as e:
            return ToolResult.fail(f"Error writing file: {e}")


class ListFilesTool(Tool):
    """List files in a directory."""

    @property
    def metadata(self) -> ToolMetadata:
        """Get tool metadata."""
        return ToolMetadata(
            name="list_files",
            description="List files and directories in the specified path.",
            parameters=(
                ToolParameter(
                    name="path",
                    type=ParameterType.STRING,
                    description="Directory path to list.",
                    required=True,
                ),
                ToolParameter(
                    name="recursive",
                    type=ParameterType.BOOLEAN,
                    description="List recursively.",
                    required=False,
                    default=False,
                ),
                ToolParameter(
                    name="pattern",
                    type=ParameterType.STRING,
                    description="Glob pattern to filter files.",
                    required=False,
                ),
            ),
            risk_level=RiskLevel.NONE,
            category="file",
            tags=("file", "list", "directory"),
            returns="List of file paths.",
        )

    async def execute(
        self,
        path: str,
        recursive: bool = False,
        pattern: str | None = None,
        **kwargs: Any,
    ) -> ToolResult:
        """Execute the list files operation.

        Args:
            path: Directory path.
            recursive: Whether to list recursively.
            pattern: Optional glob pattern.
            **kwargs: Additional arguments (ignored).

        Returns:
            ToolResult with list of files.
        """
        try:
            try:
                dir_path = _default_validator.validate(path)
            except PermissionError as e:
                return ToolResult.fail(str(e))

            if not dir_path.exists():
                return ToolResult.fail(f"Directory not found: {path}")

            if not dir_path.is_dir():
                return ToolResult.fail(f"Not a directory: {path}")

            if pattern:
                if recursive:
                    files = list(dir_path.rglob(pattern))
                else:
                    files = list(dir_path.glob(pattern))
            else:
                if recursive:
                    files = list(dir_path.rglob("*"))
                else:
                    files = list(dir_path.iterdir())

            # Format output
            entries = []
            for f in sorted(files):
                rel_path = f.relative_to(dir_path)
                is_dir = f.is_dir()
                entries.append({
                    "path": str(rel_path),
                    "is_directory": is_dir,
                    "size": f.stat().st_size if not is_dir else 0,
                })

            return ToolResult.ok(
                entries,
                directory=str(dir_path),
                count=len(entries),
            )

        except PermissionError:
            return ToolResult.fail(f"Permission denied: {path}")
        except Exception as e:
            return ToolResult.fail(f"Error listing directory: {e}")


class DeleteFileTool(Tool):
    """Delete a file."""

    @property
    def metadata(self) -> ToolMetadata:
        """Get tool metadata."""
        return ToolMetadata(
            name="delete_file",
            description="Delete a file at the specified path.",
            parameters=(
                ToolParameter(
                    name="path",
                    type=ParameterType.STRING,
                    description="Path to the file to delete.",
                    required=True,
                ),
            ),
            risk_level=RiskLevel.HIGH,
            category="file",
            tags=("file", "delete"),
            returns="Success message.",
        )

    async def execute(self, path: str, **kwargs: Any) -> ToolResult:
        """Execute the delete file operation.

        Args:
            path: Path to the file.
            **kwargs: Additional arguments (ignored).

        Returns:
            ToolResult with success status.
        """
        try:
            try:
                file_path = _default_validator.validate(path)
            except PermissionError as e:
                return ToolResult.fail(str(e))

            if not file_path.exists():
                return ToolResult.fail(f"File not found: {path}")

            if not file_path.is_file():
                return ToolResult.fail(f"Not a file: {path}")

            file_path.unlink()

            return ToolResult.ok(
                f"Successfully deleted: {file_path}",
                path=str(file_path),
            )

        except PermissionError:
            return ToolResult.fail(f"Permission denied: {path}")
        except Exception as e:
            return ToolResult.fail(f"Error deleting file: {e}")
