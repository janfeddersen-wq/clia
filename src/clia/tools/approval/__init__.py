"""
Approval workflow for tool execution.

This module provides the human-in-the-loop approval system:

- ApprovalGate: Checks if tools require approval
- ApprovalConfig: Configuration for approval rules
- ApprovalManager: Manages approval prompts and decisions

Example:
    >>> gate = ApprovalGate(config)
    >>> if gate.requires_approval(tool, args):
    ...     approved = await manager.request_approval(tool, args)
    ...     if not approved:
    ...         raise ApprovalDenied()
"""

from __future__ import annotations

__all__ = [
    "ApprovalGate",
    "ApprovalManager",
    "ApprovalConfig",
]


def __getattr__(name: str) -> object:
    """Lazy import of approval components."""
    if name == "ApprovalGate":
        from clia.tools.approval.gate import ApprovalGate

        return ApprovalGate
    if name == "ApprovalManager":
        from clia.tools.approval.manager import ApprovalManager

        return ApprovalManager
    if name == "ApprovalConfig":
        from clia.tools.approval.config import ApprovalConfig

        return ApprovalConfig
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
