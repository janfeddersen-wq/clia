"""
Tool metadata dataclasses.

This module defines the metadata structures for tools, including:

- ToolMetadata: Descriptive information about a tool
- ToolParameter: Parameter definitions with types and validation
- Tool: Base class for tool implementations
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable, Awaitable

__all__ = [
    "ToolMetadata",
    "ToolParameter",
    "ParameterType",
    "Tool",
    "ToolResult",
    "RiskLevel",
]


class ParameterType(Enum):
    """Parameter type enumeration."""

    STRING = auto()
    INTEGER = auto()
    NUMBER = auto()
    BOOLEAN = auto()
    ARRAY = auto()
    OBJECT = auto()


class RiskLevel(Enum):
    """Risk level for approval workflow."""

    NONE = auto()  # No approval needed
    LOW = auto()  # Auto-approve in normal mode
    MEDIUM = auto()  # Requires approval unless YOLO mode
    HIGH = auto()  # Always requires approval (even in YOLO mode for some ops)
    CRITICAL = auto()  # Always requires explicit approval


@dataclass(frozen=True)
class ToolParameter:
    """Definition of a tool parameter.

    Attributes:
        name: Parameter name.
        type: Parameter type.
        description: Human-readable description.
        required: Whether parameter is required.
        default: Default value.
        enum: Allowed values for enum parameters.
        min_value: Minimum value for numeric parameters.
        max_value: Maximum value for numeric parameters.
        pattern: Regex pattern for string validation.
    """

    name: str
    type: ParameterType
    description: str = ""
    required: bool = True
    default: Any = None
    enum: tuple[str, ...] | None = None
    min_value: float | None = None
    max_value: float | None = None
    pattern: str | None = None

    def to_json_schema(self) -> dict[str, Any]:
        """Convert to JSON Schema format.

        Returns:
            JSON Schema dict for this parameter.
        """
        type_map = {
            ParameterType.STRING: "string",
            ParameterType.INTEGER: "integer",
            ParameterType.NUMBER: "number",
            ParameterType.BOOLEAN: "boolean",
            ParameterType.ARRAY: "array",
            ParameterType.OBJECT: "object",
        }

        schema: dict[str, Any] = {
            "type": type_map[self.type],
            "description": self.description,
        }

        if self.enum:
            schema["enum"] = list(self.enum)
        if self.min_value is not None:
            schema["minimum"] = self.min_value
        if self.max_value is not None:
            schema["maximum"] = self.max_value
        if self.pattern:
            schema["pattern"] = self.pattern
        if self.default is not None:
            schema["default"] = self.default

        return schema


@dataclass(frozen=True)
class ToolMetadata:
    """Metadata describing a tool.

    Attributes:
        name: Unique tool name.
        description: Human-readable description.
        parameters: List of parameter definitions.
        risk_level: Risk level for approval.
        category: Tool category for grouping.
        tags: Tags for filtering.
        examples: Example usages.

    Example:
        >>> metadata = ToolMetadata(
        ...     name="read_file",
        ...     description="Read contents of a file",
        ...     parameters=[
        ...         ToolParameter(name="path", type=ParameterType.STRING),
        ...     ],
        ...     risk_level=RiskLevel.NONE,
        ... )
    """

    name: str
    description: str
    parameters: tuple[ToolParameter, ...] = field(default_factory=tuple)
    risk_level: RiskLevel = RiskLevel.MEDIUM
    category: str = "general"
    tags: tuple[str, ...] = field(default_factory=tuple)
    examples: tuple[str, ...] = field(default_factory=tuple)
    returns: str = ""  # Description of return value

    def to_json_schema(self) -> dict[str, Any]:
        """Convert to JSON Schema format for LLM function calling.

        Returns:
            JSON Schema dict for this tool.
        """
        properties = {}
        required = []

        for param in self.parameters:
            properties[param.name] = param.to_json_schema()
            if param.required:
                required.append(param.name)

        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                },
            },
        }


@dataclass
class ToolResult:
    """Result of a tool execution.

    Attributes:
        success: Whether execution succeeded.
        output: Tool output (any serializable value).
        error: Error message if failed.
        metadata: Additional metadata.
    """

    success: bool
    output: Any = None
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def ok(cls, output: Any, **metadata: Any) -> ToolResult:
        """Create a successful result.

        Args:
            output: Tool output.
            **metadata: Additional metadata.

        Returns:
            Successful ToolResult.
        """
        return cls(success=True, output=output, metadata=metadata)

    @classmethod
    def fail(cls, error: str, **metadata: Any) -> ToolResult:
        """Create a failed result.

        Args:
            error: Error message.
            **metadata: Additional metadata.

        Returns:
            Failed ToolResult.
        """
        return cls(success=False, error=error, metadata=metadata)


class Tool(ABC):
    """Base class for tool implementations.

    Subclasses must implement the metadata property and execute method.

    Example:
        >>> class ReadFileTool(Tool):
        ...     @property
        ...     def metadata(self) -> ToolMetadata:
        ...         return ToolMetadata(name="read_file", ...)
        ...
        ...     async def execute(self, path: str) -> ToolResult:
        ...         content = Path(path).read_text()
        ...         return ToolResult.ok(content)
    """

    @property
    @abstractmethod
    def metadata(self) -> ToolMetadata:
        """Get tool metadata.

        Returns:
            ToolMetadata for this tool.
        """
        ...

    @abstractmethod
    async def execute(self, **kwargs: Any) -> ToolResult:
        """Execute the tool.

        Args:
            **kwargs: Tool parameters.

        Returns:
            ToolResult with output or error.
        """
        ...

    @property
    def name(self) -> str:
        """Get tool name."""
        return self.metadata.name

    @property
    def risk_level(self) -> RiskLevel:
        """Get tool risk level."""
        return self.metadata.risk_level

    def validate_args(self, **kwargs: Any) -> list[str]:
        """Validate tool arguments.

        Args:
            **kwargs: Arguments to validate.

        Returns:
            List of validation error messages (empty if valid).
        """
        errors: list[str] = []

        for param in self.metadata.parameters:
            if param.required and param.name not in kwargs:
                errors.append(f"Missing required parameter: {param.name}")

        for key in kwargs:
            if not any(p.name == key for p in self.metadata.parameters):
                errors.append(f"Unknown parameter: {key}")

        return errors
