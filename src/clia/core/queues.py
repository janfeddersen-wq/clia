"""
Bounded async queues with backpressure.

This module provides async queue implementations with:

- Bounded capacity with configurable overflow behavior
- Backpressure signaling
- Priority support
- Metrics and monitoring

Example:
    >>> queue = BoundedQueue(maxsize=100)
    >>> await queue.put(item)
    >>> item = await queue.get()
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from enum import Enum, auto
from heapq import heappop, heappush
from typing import Generic, TypeVar

__all__ = [
    "BoundedQueue",
    "PriorityQueue",
    "OverflowPolicy",
    "QueueMetrics",
]

logger = logging.getLogger(__name__)

T = TypeVar("T")


class OverflowPolicy(Enum):
    """Policy for handling queue overflow."""

    BLOCK = auto()  # Block until space available (default asyncio behavior)
    DROP_OLDEST = auto()  # Drop oldest item to make room
    DROP_NEWEST = auto()  # Drop the new item (don't enqueue)
    RAISE = auto()  # Raise an exception


@dataclass
class QueueMetrics:
    """Metrics for queue monitoring.

    Attributes:
        enqueued: Total items enqueued.
        dequeued: Total items dequeued.
        dropped: Total items dropped due to overflow.
        current_size: Current queue size.
        max_size: Maximum queue size.
        high_water_mark: Highest size reached.
    """

    enqueued: int = 0
    dequeued: int = 0
    dropped: int = 0
    current_size: int = 0
    max_size: int = 0
    high_water_mark: int = 0


class BoundedQueue(Generic[T]):
    """Bounded async queue with backpressure support.

    This queue provides bounded capacity with configurable behavior
    when the queue is full. It also tracks metrics for monitoring.

    Attributes:
        maxsize: Maximum queue size.
        policy: Overflow policy.
        metrics: Queue metrics.

    Example:
        >>> queue = BoundedQueue(maxsize=100, policy=OverflowPolicy.DROP_OLDEST)
        >>> await queue.put("item")
        >>> item = await queue.get()
    """

    def __init__(
        self,
        maxsize: int = 0,
        policy: OverflowPolicy = OverflowPolicy.BLOCK,
    ) -> None:
        """Initialize the queue.

        Args:
            maxsize: Maximum size (0 for unlimited).
            policy: Overflow policy.
        """
        self._queue: asyncio.Queue[T] = asyncio.Queue(maxsize=maxsize)
        self._maxsize = maxsize
        self._policy = policy
        self._metrics = QueueMetrics(max_size=maxsize)
        self._backpressure_threshold = int(maxsize * 0.8) if maxsize > 0 else 0
        self._backpressure_event = asyncio.Event()
        self._backpressure_event.set()  # Not under backpressure initially
        self._lock = asyncio.Lock()

    @property
    def maxsize(self) -> int:
        """Get maximum size."""
        return self._maxsize

    @property
    def policy(self) -> OverflowPolicy:
        """Get overflow policy."""
        return self._policy

    @property
    def metrics(self) -> QueueMetrics:
        """Get queue metrics."""
        self._metrics.current_size = self._queue.qsize()
        return self._metrics

    def qsize(self) -> int:
        """Get current queue size."""
        return self._queue.qsize()

    def empty(self) -> bool:
        """Check if queue is empty."""
        return self._queue.empty()

    def full(self) -> bool:
        """Check if queue is full."""
        return self._queue.full()

    def is_backpressured(self) -> bool:
        """Check if queue is under backpressure."""
        return not self._backpressure_event.is_set()

    async def put(self, item: T, timeout: float | None = None) -> bool:
        """Put an item in the queue.

        Args:
            item: Item to enqueue.
            timeout: Optional timeout.

        Returns:
            True if item was enqueued, False if dropped.

        Raises:
            asyncio.QueueFull: If policy is RAISE and queue is full.
            asyncio.TimeoutError: If timeout is reached.
        """
        async with self._lock:
            if self._maxsize > 0 and self._queue.qsize() >= self._maxsize:
                if self._policy == OverflowPolicy.DROP_NEWEST:
                    self._metrics.dropped += 1
                    logger.debug("Queue full, dropping newest item")
                    return False
                elif self._policy == OverflowPolicy.DROP_OLDEST:
                    try:
                        self._queue.get_nowait()
                        self._metrics.dropped += 1
                        logger.debug("Queue full, dropped oldest item")
                    except asyncio.QueueEmpty:
                        pass
                elif self._policy == OverflowPolicy.RAISE:
                    raise asyncio.QueueFull()
                # BLOCK falls through to normal put

        # Put outside lock for BLOCK policy to allow concurrent waits
        if timeout is not None:
            await asyncio.wait_for(self._queue.put(item), timeout=timeout)
        else:
            await self._queue.put(item)

        self._metrics.enqueued += 1
        self._update_high_water_mark()
        self._check_backpressure()

        return True

    def put_nowait(self, item: T) -> bool:
        """Put an item without waiting.

        Args:
            item: Item to enqueue.

        Returns:
            True if item was enqueued, False if dropped.

        Raises:
            asyncio.QueueFull: If policy is RAISE and queue is full.
        """
        # Note: For truly concurrent access, this should use a threading lock
        # For asyncio single-threaded use, this is fine without the async lock
        if self._maxsize > 0 and self._queue.qsize() >= self._maxsize:
            if self._policy == OverflowPolicy.DROP_NEWEST:
                self._metrics.dropped += 1
                return False
            elif self._policy == OverflowPolicy.DROP_OLDEST:
                try:
                    self._queue.get_nowait()
                    self._metrics.dropped += 1
                except asyncio.QueueEmpty:
                    pass
            elif self._policy == OverflowPolicy.RAISE:
                raise asyncio.QueueFull()

        self._queue.put_nowait(item)
        self._metrics.enqueued += 1
        self._update_high_water_mark()
        self._check_backpressure()

        return True

    async def get(self, timeout: float | None = None) -> T:
        """Get an item from the queue.

        Args:
            timeout: Optional timeout.

        Returns:
            The item.

        Raises:
            asyncio.TimeoutError: If timeout is reached.
        """
        if timeout is not None:
            item = await asyncio.wait_for(self._queue.get(), timeout=timeout)
        else:
            item = await self._queue.get()

        self._metrics.dequeued += 1
        self._check_backpressure()

        return item

    def get_nowait(self) -> T:
        """Get an item without waiting.

        Returns:
            The item.

        Raises:
            asyncio.QueueEmpty: If queue is empty.
        """
        item = self._queue.get_nowait()
        self._metrics.dequeued += 1
        self._check_backpressure()
        return item

    async def wait_for_backpressure_relief(self) -> None:
        """Wait until backpressure is relieved."""
        await self._backpressure_event.wait()

    def _update_high_water_mark(self) -> None:
        """Update high water mark."""
        current = self._queue.qsize()
        if current > self._metrics.high_water_mark:
            self._metrics.high_water_mark = current

    def _check_backpressure(self) -> None:
        """Check and update backpressure status."""
        if self._backpressure_threshold > 0:
            current = self._queue.qsize()
            if current >= self._backpressure_threshold:
                self._backpressure_event.clear()
            elif current < self._backpressure_threshold * 0.5:
                self._backpressure_event.set()


@dataclass(order=True)
class _PriorityItem(Generic[T]):
    """Wrapper for priority queue items."""

    priority: int
    sequence: int = field(compare=True)
    item: T = field(compare=False)


class PriorityQueue(Generic[T]):
    """Async priority queue.

    Lower priority values are dequeued first.

    Example:
        >>> queue = PriorityQueue()
        >>> await queue.put("low", priority=10)
        >>> await queue.put("high", priority=1)
        >>> await queue.get()  # Returns "high"
    """

    def __init__(self, maxsize: int = 0) -> None:
        """Initialize the priority queue.

        Args:
            maxsize: Maximum size (0 for unlimited).
        """
        self._heap: list[_PriorityItem[T]] = []
        self._maxsize = maxsize
        self._sequence = 0
        self._condition = asyncio.Condition()

    def qsize(self) -> int:
        """Get current size."""
        return len(self._heap)

    def empty(self) -> bool:
        """Check if empty."""
        return len(self._heap) == 0

    def full(self) -> bool:
        """Check if full."""
        return self._maxsize > 0 and len(self._heap) >= self._maxsize

    async def put(self, item: T, priority: int = 0) -> None:
        """Put an item with priority.

        Args:
            item: Item to enqueue.
            priority: Priority (lower = higher priority).
        """
        async with self._condition:
            while self.full():
                await self._condition.wait()
            
            entry = _PriorityItem(priority=priority, sequence=self._sequence, item=item)
            self._sequence += 1
            heappush(self._heap, entry)
            self._condition.notify_all()

    async def get(self) -> T:
        """Get the highest priority item.

        Returns:
            The item with lowest priority value.
        """
        async with self._condition:
            while self.empty():
                await self._condition.wait()
            
            entry = heappop(self._heap)
            self._condition.notify_all()
            return entry.item

    def put_nowait(self, item: T, priority: int = 0) -> None:
        """Put an item without waiting.

        Args:
            item: Item to enqueue.
            priority: Priority (lower = higher priority).

        Raises:
            asyncio.QueueFull: If queue is full.
        """
        if self.full():
            raise asyncio.QueueFull()
        
        entry = _PriorityItem(priority=priority, sequence=self._sequence, item=item)
        self._sequence += 1
        heappush(self._heap, entry)

    def get_nowait(self) -> T:
        """Get item without waiting.

        Returns:
            The item with lowest priority value.

        Raises:
            asyncio.QueueEmpty: If queue is empty.
        """
        if self.empty():
            raise asyncio.QueueEmpty()
        
        return heappop(self._heap).item
