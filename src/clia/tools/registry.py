"""
Tool registry with discovery.

This module provides the central registry for all available tools,
including built-in tools and plugins.

Example:
    >>> registry = ToolRegistry(config, approval_config)
    >>> await registry.discover()
    >>> tools = registry.list_all()
    >>> tool = registry.get("read_file")
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from clia.config.models import ApprovalConfig, ToolsConfig
    from clia.tools.metadata import Tool, ToolMetadata

__all__ = ["ToolRegistry"]

logger = logging.getLogger(__name__)


class ToolRegistry:
    """Central registry for tools.

    Manages tool registration, discovery, and retrieval.

    Attributes:
        tools: Dictionary of registered tools.

    Example:
        >>> registry = ToolRegistry(config, approval_config)
        >>> await registry.discover()
        >>> tool = registry.get("read_file")
    """

    def __init__(
        self,
        config: ToolsConfig,
        approval_config: ApprovalConfig,
    ) -> None:
        """Initialize the tool registry.

        Args:
            config: Tools configuration.
            approval_config: Approval workflow configuration.
        """
        self._config = config
        self._approval_config = approval_config
        self._tools: dict[str, Tool] = {}

    @property
    def tools(self) -> dict[str, Tool]:
        """Get all registered tools."""
        return self._tools.copy()

    async def discover(self) -> None:
        """Discover and register all available tools.

        This loads built-in tools and plugins from configured directories.
        """
        # Load built-in tools
        await self._load_builtin_tools()

        # Load plugins
        await self._load_plugins()

        logger.info(f"Discovered {len(self._tools)} tools")

    async def _load_builtin_tools(self) -> None:
        """Load built-in tools based on configuration."""
        from clia.tools.builtin.file_ops import (
            ReadFileTool,
            WriteFileTool,
            ListFilesTool,
            DeleteFileTool,
        )
        from clia.tools.builtin.shell import ShellExecuteTool
        from clia.tools.builtin.search import GrepTool, FindFilesTool

        if self._config.builtin.file_ops:
            self.register(ReadFileTool())
            self.register(WriteFileTool())
            self.register(ListFilesTool())
            self.register(DeleteFileTool())

        if self._config.builtin.shell:
            self.register(ShellExecuteTool(self._config.shell))

        if self._config.builtin.search:
            self.register(GrepTool())
            self.register(FindFilesTool())

    async def _load_plugins(self) -> None:
        """Load plugins from configured directories."""
        from clia.tools.discovery import discover_plugins

        for plugin_dir in self._config.plugin_dirs:
            expanded_dir = plugin_dir.expanduser()
            if expanded_dir.exists():
                plugins = await discover_plugins(expanded_dir)
                for plugin in plugins:
                    self.register(plugin)

    def register(self, tool: Tool) -> None:
        """Register a tool.

        Args:
            tool: Tool to register.

        Raises:
            ValueError: If a tool with the same name is already registered.
        """
        if tool.name in self._tools:
            raise ValueError(f"Tool already registered: {tool.name}")

        self._tools[tool.name] = tool
        logger.debug(f"Registered tool: {tool.name}")

    def unregister(self, name: str) -> bool:
        """Unregister a tool.

        Args:
            name: Tool name.

        Returns:
            True if unregistered, False if not found.
        """
        if name in self._tools:
            del self._tools[name]
            logger.debug(f"Unregistered tool: {name}")
            return True
        return False

    def get(self, name: str) -> Tool | None:
        """Get a tool by name.

        Args:
            name: Tool name.

        Returns:
            Tool or None if not found.
        """
        return self._tools.get(name)

    def list_all(self) -> list[Tool]:
        """List all registered tools.

        Returns:
            List of all tools.
        """
        return list(self._tools.values())

    def list_by_category(self, category: str) -> list[Tool]:
        """List tools in a category.

        Args:
            category: Category name.

        Returns:
            List of tools in the category.
        """
        return [
            tool
            for tool in self._tools.values()
            if tool.metadata.category == category
        ]

    def get_metadata(self) -> list[ToolMetadata]:
        """Get metadata for all tools.

        Returns:
            List of tool metadata.
        """
        return [tool.metadata for tool in self._tools.values()]

    def get_json_schemas(self) -> list[dict[str, Any]]:
        """Get JSON schemas for all tools (for LLM function calling).

        Returns:
            List of JSON schema dicts (OpenAI format).
        """
        return [tool.metadata.to_json_schema() for tool in self._tools.values()]

    def get_tool_schemas(self) -> list[dict[str, Any]]:
        """Get tool schemas in Anthropic format.

        Returns:
            List of tool schema dicts for Anthropic API.
        """
        schemas = []
        for tool in self._tools.values():
            properties = {}
            required = []
            for param in tool.metadata.parameters:
                properties[param.name] = param.to_json_schema()
                if param.required:
                    required.append(param.name)

            schemas.append({
                "name": tool.name,
                "description": tool.metadata.description,
                "input_schema": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                },
            })
        return schemas

    async def execute(self, name: str, args: dict[str, Any]) -> Any:
        """Execute a tool by name.

        Args:
            name: Tool name.
            args: Tool arguments.

        Returns:
            Tool execution result.

        Raises:
            ValueError: If tool is not found.
        """
        tool = self.get(name)
        if tool is None:
            raise ValueError(f"Tool not found: {name}")

        validation_errors = tool.validate_args(**args)
        if validation_errors:
            return {"error": f"Validation errors: {', '.join(validation_errors)}"}

        result = await tool.execute(**args)
        if result.success:
            return result.output
        else:
            return {"error": result.error}

    def requires_approval(self, name: str, **kwargs: Any) -> bool:
        """Check if a tool call requires approval.

        Args:
            name: Tool name.
            **kwargs: Tool arguments.

        Returns:
            True if approval is required.
        """
        if self._approval_config.yolo_mode:
            return False

        tool = self.get(name)
        if tool is None:
            return True  # Unknown tools always need approval

        # Check if explicitly dangerous
        if name in self._approval_config.dangerous_operations:
            return True

        # Check auto-approve patterns
        import re

        for pattern in self._approval_config.auto_approve_patterns:
            # Pattern format: "tool_name:arg_pattern"
            if ":" in pattern:
                tool_pattern, arg_pattern = pattern.split(":", 1)
                if re.match(tool_pattern, name):
                    # Check if any arg matches
                    for arg_value in kwargs.values():
                        if isinstance(arg_value, str) and re.match(arg_pattern, arg_value):
                            return False
            elif re.match(pattern, name):
                return False

        # Default based on risk level
        from clia.tools.metadata import RiskLevel

        return tool.risk_level.value >= RiskLevel.MEDIUM.value
