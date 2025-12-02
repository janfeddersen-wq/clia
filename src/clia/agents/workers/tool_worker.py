"""
Tool execution worker.

This module provides a background worker for executing tools.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from clia.core.event_bus import EventBus
    from clia.core.queues import BoundedQueue
    from clia.tools.approval.manager import ApprovalManager
    from clia.tools.registry import ToolRegistry

__all__ = ["ToolWorker", "ToolRequest", "ToolResponse"]

logger = logging.getLogger(__name__)


@dataclass
class ToolRequest:
    """Request for tool execution.

    Attributes:
        id: Request ID.
        tool_name: Tool to execute.
        arguments: Tool arguments.
        require_approval: Force approval check.
    """

    id: str
    tool_name: str
    arguments: dict[str, Any] = field(default_factory=dict)
    require_approval: bool = True


@dataclass
class ToolResponse:
    """Response from tool execution.

    Attributes:
        request_id: Original request ID.
        success: Whether execution succeeded.
        output: Tool output.
        error: Error message if failed.
        duration_ms: Execution duration.
    """

    request_id: str
    success: bool
    output: Any = None
    error: str | None = None
    duration_ms: float = 0.0


class ToolWorker:
    """Background worker for tool execution.

    Executes tools with approval workflow integration.

    Attributes:
        is_running: Whether the worker is running.
        pending_count: Number of pending requests.

    Example:
        >>> worker = ToolWorker(registry, request_queue, response_queue)
        >>> await worker.start()
        >>> await request_queue.put(ToolRequest(...))
        >>> response = await response_queue.get()
    """

    def __init__(
        self,
        registry: ToolRegistry,
        request_queue: BoundedQueue[ToolRequest],
        response_queue: BoundedQueue[ToolResponse],
        approval_manager: ApprovalManager | None = None,
        event_bus: EventBus | None = None,
    ) -> None:
        """Initialize the worker.

        Args:
            registry: Tool registry.
            request_queue: Queue for incoming requests.
            response_queue: Queue for outgoing responses.
            approval_manager: Approval manager.
            event_bus: Event bus.
        """
        self._registry = registry
        self._request_queue = request_queue
        self._response_queue = response_queue
        self._approval_manager = approval_manager
        self._event_bus = event_bus
        self._is_running = False
        self._task: asyncio.Task[None] | None = None

    @property
    def is_running(self) -> bool:
        """Check if worker is running."""
        return self._is_running

    @property
    def pending_count(self) -> int:
        """Get number of pending requests."""
        return self._request_queue.qsize()

    async def start(self) -> None:
        """Start the worker."""
        if self._is_running:
            return

        self._is_running = True
        self._task = asyncio.create_task(
            self._process_loop(),
            name="tool-worker",
        )
        logger.info("Tool worker started")

    async def stop(self) -> None:
        """Stop the worker."""
        self._is_running = False

        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

        logger.info("Tool worker stopped")

    async def _process_loop(self) -> None:
        """Main processing loop."""
        while self._is_running:
            try:
                request = await asyncio.wait_for(
                    self._request_queue.get(),
                    timeout=1.0,
                )

                response = await self._process_request(request)
                await self._response_queue.put(response)

            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception(f"Error in tool worker: {e}")

    async def _process_request(self, request: ToolRequest) -> ToolResponse:
        """Process a single request.

        Args:
            request: Request to process.

        Returns:
            ToolResponse.
        """
        start_time = time.monotonic()

        # Get tool
        tool = self._registry.get(request.tool_name)
        if tool is None:
            return ToolResponse(
                request_id=request.id,
                success=False,
                error=f"Tool not found: {request.tool_name}",
            )

        # Check approval
        if request.require_approval and self._approval_manager is not None:
            from clia.tools.approval.gate import ApprovalGate, ApprovalDecision

            # Create a simple decision for now
            if self._registry.requires_approval(request.tool_name, **request.arguments):
                decision = ApprovalDecision(
                    requires_approval=True,
                    reason="Tool requires approval",
                    risk_level=tool.risk_level.name.lower(),
                )

                response = await self._approval_manager.request_approval(
                    tool,
                    request.arguments,
                    decision,
                )

                if not response.approved:
                    return ToolResponse(
                        request_id=request.id,
                        success=False,
                        error=f"Tool execution denied: {response.reason}",
                        duration_ms=(time.monotonic() - start_time) * 1000,
                    )

        # Execute tool
        try:
            result = await tool.execute(**request.arguments)
            duration_ms = (time.monotonic() - start_time) * 1000

            if result.success:
                return ToolResponse(
                    request_id=request.id,
                    success=True,
                    output=result.output,
                    duration_ms=duration_ms,
                )
            else:
                return ToolResponse(
                    request_id=request.id,
                    success=False,
                    error=result.error,
                    duration_ms=duration_ms,
                )

        except Exception as e:
            logger.exception(f"Error executing tool {request.tool_name}: {e}")
            return ToolResponse(
                request_id=request.id,
                success=False,
                error=str(e),
                duration_ms=(time.monotonic() - start_time) * 1000,
            )
