"""
LLM request worker.

This module provides a background worker for processing LLM requests.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from clia.agents.base import BaseAgent
    from clia.core.queues import BoundedQueue
    from clia.core.rate_limiter import RateLimiter

__all__ = ["LLMWorker", "LLMRequest", "LLMResponse"]

logger = logging.getLogger(__name__)


@dataclass
class LLMRequest:
    """Request for LLM processing.

    Attributes:
        id: Request ID.
        agent_name: Agent to use.
        message: Message to process.
        context: Additional context.
    """

    id: str
    agent_name: str
    message: str
    context: dict[str, Any] | None = None


@dataclass
class LLMResponse:
    """Response from LLM processing.

    Attributes:
        request_id: Original request ID.
        content: Response content.
        success: Whether processing succeeded.
        error: Error message if failed.
    """

    request_id: str
    content: str
    success: bool
    error: str | None = None


class LLMWorker:
    """Background worker for LLM requests.

    Processes LLM requests from a queue with rate limiting.

    Attributes:
        is_running: Whether the worker is running.
        pending_count: Number of pending requests.

    Example:
        >>> worker = LLMWorker(agents, request_queue, response_queue)
        >>> await worker.start()
        >>> await request_queue.put(LLMRequest(...))
        >>> response = await response_queue.get()
    """

    def __init__(
        self,
        agents: dict[str, BaseAgent],
        request_queue: BoundedQueue[LLMRequest],
        response_queue: BoundedQueue[LLMResponse],
        rate_limiter: RateLimiter | None = None,
    ) -> None:
        """Initialize the worker.

        Args:
            agents: Available agents.
            request_queue: Queue for incoming requests.
            response_queue: Queue for outgoing responses.
            rate_limiter: Optional rate limiter.
        """
        self._agents = agents
        self._request_queue = request_queue
        self._response_queue = response_queue
        self._rate_limiter = rate_limiter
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
            name="llm-worker",
        )
        logger.info("LLM worker started")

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

        logger.info("LLM worker stopped")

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
                logger.exception(f"Error in LLM worker: {e}")

    async def _process_request(self, request: LLMRequest) -> LLMResponse:
        """Process a single request.

        Args:
            request: Request to process.

        Returns:
            LLMResponse.
        """
        # Rate limiting
        if self._rate_limiter is not None:
            await self._rate_limiter.acquire()

        # Get agent
        agent = self._agents.get(request.agent_name)
        if agent is None:
            return LLMResponse(
                request_id=request.id,
                content="",
                success=False,
                error=f"Agent not found: {request.agent_name}",
            )

        # Process request
        try:
            from clia.agents.base import AgentContext

            context = AgentContext(**(request.context or {}))
            response = await agent.run(request.message, context)

            return LLMResponse(
                request_id=request.id,
                content=response.content,
                success=True,
            )

        except Exception as e:
            logger.exception(f"Error processing request {request.id}: {e}")
            return LLMResponse(
                request_id=request.id,
                content="",
                success=False,
                error=str(e),
            )
