"""
Approval gate implementation.

This module provides the ApprovalGate class which determines
whether a tool execution requires human approval.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from clia.config.models import ApprovalConfig
    from clia.tools.metadata import Tool

__all__ = ["ApprovalGate", "ApprovalDecision"]


class ApprovalDecision:
    """Result of an approval check.

    Attributes:
        requires_approval: Whether approval is needed.
        reason: Reason for the decision.
        risk_level: Risk level of the operation.
    """

    def __init__(
        self,
        requires_approval: bool,
        reason: str = "",
        risk_level: str = "medium",
    ) -> None:
        """Initialize approval decision.

        Args:
            requires_approval: Whether approval is needed.
            reason: Reason for decision.
            risk_level: Risk level.
        """
        self.requires_approval = requires_approval
        self.reason = reason
        self.risk_level = risk_level

    def __bool__(self) -> bool:
        """Return whether approval is required."""
        return self.requires_approval


class ApprovalGate:
    """Determines whether tool executions require approval.

    The gate checks various rules to decide if human approval
    is needed before executing a tool.

    Attributes:
        config: Approval configuration.
        yolo_mode: Whether YOLO mode is enabled.

    Example:
        >>> gate = ApprovalGate(config)
        >>> decision = gate.check(tool, {"path": "/etc/passwd"})
        >>> if decision.requires_approval:
        ...     print(f"Approval needed: {decision.reason}")
    """

    def __init__(self, config: ApprovalConfig) -> None:
        """Initialize the approval gate.

        Args:
            config: Approval configuration.
        """
        self._config = config
        self._compiled_patterns: list[tuple[re.Pattern[str], re.Pattern[str] | None]] = []
        self._compile_patterns()

    @property
    def yolo_mode(self) -> bool:
        """Check if YOLO mode is enabled."""
        return self._config.yolo_mode

    def _compile_patterns(self) -> None:
        """Compile auto-approve patterns for efficiency."""
        for pattern in self._config.auto_approve_patterns:
            if ":" in pattern:
                tool_pattern, arg_pattern = pattern.split(":", 1)
                self._compiled_patterns.append(
                    (re.compile(tool_pattern), re.compile(arg_pattern))
                )
            else:
                self._compiled_patterns.append((re.compile(pattern), None))

    def check(self, tool: Tool, args: dict[str, Any]) -> ApprovalDecision:
        """Check if a tool execution requires approval.

        Args:
            tool: The tool to check.
            args: Tool arguments.

        Returns:
            ApprovalDecision with result.
        """
        # YOLO mode skips all approvals
        if self._config.yolo_mode:
            return ApprovalDecision(
                requires_approval=False,
                reason="YOLO mode enabled",
                risk_level="yolo",
            )

        # Check if explicitly dangerous
        if tool.name in self._config.dangerous_operations:
            return ApprovalDecision(
                requires_approval=True,
                reason=f"{tool.name} is marked as dangerous",
                risk_level="high",
            )

        # Check auto-approve patterns
        for tool_pattern, arg_pattern in self._compiled_patterns:
            if tool_pattern.match(tool.name):
                if arg_pattern is None:
                    return ApprovalDecision(
                        requires_approval=False,
                        reason=f"Auto-approved by pattern: {tool_pattern.pattern}",
                        risk_level="low",
                    )
                # Check if any arg matches
                for arg_value in args.values():
                    if isinstance(arg_value, str) and arg_pattern.match(arg_value):
                        return ApprovalDecision(
                            requires_approval=False,
                            reason=f"Auto-approved by pattern: {tool_pattern.pattern}:{arg_pattern.pattern}",
                            risk_level="low",
                        )

        # Check risk level
        from clia.tools.metadata import RiskLevel

        if tool.risk_level == RiskLevel.NONE:
            return ApprovalDecision(
                requires_approval=False,
                reason="Tool has no risk",
                risk_level="none",
            )
        elif tool.risk_level == RiskLevel.LOW:
            return ApprovalDecision(
                requires_approval=False,
                reason="Tool has low risk",
                risk_level="low",
            )
        elif tool.risk_level == RiskLevel.CRITICAL:
            return ApprovalDecision(
                requires_approval=True,
                reason="Tool has critical risk",
                risk_level="critical",
            )
        else:
            return ApprovalDecision(
                requires_approval=True,
                reason=f"Tool has {tool.risk_level.name.lower()} risk",
                risk_level=tool.risk_level.name.lower(),
            )

    def set_yolo_mode(self, enabled: bool) -> None:
        """Set YOLO mode.

        Args:
            enabled: Whether to enable YOLO mode.
        """
        self._config.yolo_mode = enabled
