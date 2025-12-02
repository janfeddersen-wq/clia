"""
Approval manager for tool execution.

This module provides the ApprovalManager which handles the
user interaction for approving or denying tool executions.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable, Awaitable

if TYPE_CHECKING:
    from clia.core.event_bus import EventBus
    from clia.tools.approval.config import ApprovalConfig
    from clia.tools.approval.gate import ApprovalDecision
    from clia.tools.metadata import Tool

__all__ = ["ApprovalManager", "ApprovalRequest", "ApprovalResponse"]

logger = logging.getLogger(__name__)


@dataclass
class ApprovalRequest:
    """Request for tool approval.

    Attributes:
        tool_name: Name of the tool.
        tool_description: Tool description.
        arguments: Tool arguments.
        risk_level: Risk level.
        reason: Reason approval is needed.
    """

    tool_name: str
    tool_description: str
    arguments: dict[str, Any]
    risk_level: str
    reason: str


@dataclass
class ApprovalResponse:
    """Response to an approval request.

    Attributes:
        approved: Whether approved.
        reason: Reason for decision.
        remember: Whether to remember this decision.
    """

    approved: bool
    reason: str = ""
    remember: bool = False


class ApprovalManager:
    """Manages approval requests and responses.

    Coordinates between the approval gate and UI to get human
    approval for tool executions.

    Attributes:
        pending_requests: Number of pending approval requests.

    Example:
        >>> manager = ApprovalManager(config, event_bus)
        >>> response = await manager.request_approval(tool, args)
        >>> if response.approved:
        ...     await tool.execute(**args)
    """

    def __init__(
        self,
        config: ApprovalConfig,
        event_bus: EventBus | None = None,
    ) -> None:
        """Initialize the approval manager.

        Args:
            config: Approval configuration.
            event_bus: Event bus for UI communication.
        """
        self._config = config
        self._event_bus = event_bus
        self._pending: dict[str, asyncio.Future[ApprovalResponse]] = {}
        self._prompt_callback: Callable[
            [ApprovalRequest], Awaitable[ApprovalResponse]
        ] | None = None
        self._remembered_decisions: dict[str, bool] = {}

    @property
    def pending_requests(self) -> int:
        """Get number of pending requests."""
        return len(self._pending)

    def set_prompt_callback(
        self,
        callback: Callable[[ApprovalRequest], Awaitable[ApprovalResponse]],
    ) -> None:
        """Set the callback for prompting the user.

        Args:
            callback: Async function to prompt user.
        """
        self._prompt_callback = callback

    async def request_approval(
        self,
        tool: Tool,
        arguments: dict[str, Any],
        decision: ApprovalDecision,
    ) -> ApprovalResponse:
        """Request approval for a tool execution.

        Args:
            tool: The tool.
            arguments: Tool arguments.
            decision: The approval decision that required approval.

        Returns:
            ApprovalResponse with decision.

        Raises:
            TimeoutError: If approval times out.
        """
        # Check remembered decisions
        cache_key = self._get_cache_key(tool.name, arguments)
        if cache_key in self._remembered_decisions:
            approved = self._remembered_decisions[cache_key]
            return ApprovalResponse(
                approved=approved,
                reason="Remembered decision",
                remember=True,
            )

        # Create request
        request = ApprovalRequest(
            tool_name=tool.name,
            tool_description=tool.metadata.description,
            arguments=arguments,
            risk_level=decision.risk_level,
            reason=decision.reason,
        )

        # Get response
        if self._prompt_callback is not None:
            try:
                response = await asyncio.wait_for(
                    self._prompt_callback(request),
                    timeout=self._config.timeout,
                )
            except asyncio.TimeoutError:
                logger.warning(f"Approval timeout for {tool.name}")
                response = ApprovalResponse(
                    approved=False,
                    reason="Approval timed out",
                )
        else:
            # No callback, default to denied
            logger.warning(f"No approval callback, denying {tool.name}")
            response = ApprovalResponse(
                approved=False,
                reason="No approval callback configured",
            )

        # Remember if requested
        if response.remember:
            self._remembered_decisions[cache_key] = response.approved

        return response

    def _get_cache_key(self, tool_name: str, arguments: dict[str, Any]) -> str:
        """Get cache key for remembered decisions.

        Args:
            tool_name: Tool name.
            arguments: Tool arguments.

        Returns:
            Cache key string.
        """
        import json

        args_str = json.dumps(arguments, sort_keys=True)
        return f"{tool_name}:{args_str}"

    def clear_remembered_decisions(self) -> None:
        """Clear all remembered decisions."""
        self._remembered_decisions.clear()

    def approve_all_pending(self) -> int:
        """Approve all pending requests.

        Returns:
            Number of requests approved.
        """
        count = 0
        for future in self._pending.values():
            if not future.done():
                future.set_result(
                    ApprovalResponse(approved=True, reason="Bulk approved")
                )
                count += 1
        return count

    def deny_all_pending(self) -> int:
        """Deny all pending requests.

        Returns:
            Number of requests denied.
        """
        count = 0
        for future in self._pending.values():
            if not future.done():
                future.set_result(
                    ApprovalResponse(approved=False, reason="Bulk denied")
                )
                count += 1
        return count
