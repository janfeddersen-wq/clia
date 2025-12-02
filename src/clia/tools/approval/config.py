"""
YOLO mode and approval configuration.

This module provides utilities for managing approval configuration
at runtime, including YOLO mode toggling.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

__all__ = ["ApprovalConfig", "ApprovalRule"]


@dataclass
class ApprovalRule:
    """A rule for approval decisions.

    Attributes:
        pattern: Regex pattern to match.
        action: Action to take ("approve", "deny", "ask").
        scope: Scope of the rule ("tool", "arg", "both").
    """

    pattern: str
    action: str = "ask"  # approve, deny, ask
    scope: str = "tool"  # tool, arg, both


@dataclass
class ApprovalConfig:
    """Runtime approval configuration.

    This is a runtime version of the config model, allowing
    dynamic updates to approval rules.

    Attributes:
        yolo_mode: Skip all approvals.
        dangerous_operations: Always-require-approval operations.
        auto_approve_patterns: Patterns for auto-approval.
        custom_rules: Additional custom rules.
        timeout: Prompt timeout in seconds.
    """

    yolo_mode: bool = False
    dangerous_operations: list[str] = field(default_factory=list)
    auto_approve_patterns: list[str] = field(default_factory=list)
    custom_rules: list[ApprovalRule] = field(default_factory=list)
    timeout: int = 60

    @classmethod
    def from_config(cls, config: Any) -> ApprovalConfig:
        """Create from a config model.

        Args:
            config: ApprovalConfig from config.models.

        Returns:
            Runtime ApprovalConfig.
        """
        return cls(
            yolo_mode=config.yolo_mode,
            dangerous_operations=list(config.dangerous_operations),
            auto_approve_patterns=list(config.auto_approve_patterns),
            timeout=config.timeout,
        )

    def add_dangerous_operation(self, operation: str) -> None:
        """Add a dangerous operation.

        Args:
            operation: Operation name.
        """
        if operation not in self.dangerous_operations:
            self.dangerous_operations.append(operation)

    def remove_dangerous_operation(self, operation: str) -> bool:
        """Remove a dangerous operation.

        Args:
            operation: Operation name.

        Returns:
            True if removed.
        """
        if operation in self.dangerous_operations:
            self.dangerous_operations.remove(operation)
            return True
        return False

    def add_auto_approve_pattern(self, pattern: str) -> None:
        """Add an auto-approve pattern.

        Args:
            pattern: Regex pattern.
        """
        if pattern not in self.auto_approve_patterns:
            self.auto_approve_patterns.append(pattern)

    def remove_auto_approve_pattern(self, pattern: str) -> bool:
        """Remove an auto-approve pattern.

        Args:
            pattern: Pattern to remove.

        Returns:
            True if removed.
        """
        if pattern in self.auto_approve_patterns:
            self.auto_approve_patterns.remove(pattern)
            return True
        return False

    def toggle_yolo_mode(self) -> bool:
        """Toggle YOLO mode.

        Returns:
            New YOLO mode state.
        """
        self.yolo_mode = not self.yolo_mode
        return self.yolo_mode
