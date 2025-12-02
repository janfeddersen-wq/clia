"""
Tests for clia.core.queues module.
"""

from __future__ import annotations

import asyncio

import pytest

from clia.core.queues import BoundedQueue, OverflowPolicy, PriorityQueue


class TestBoundedQueue:
    """Tests for BoundedQueue."""

    @pytest.mark.asyncio
    async def test_basic_put_get(self) -> None:
        """Test basic put and get operations."""
        queue: BoundedQueue[str] = BoundedQueue(maxsize=10)
        await queue.put("item1")
        await queue.put("item2")

        assert await queue.get() == "item1"
        assert await queue.get() == "item2"

    @pytest.mark.asyncio
    async def test_drop_oldest_policy(self) -> None:
        """Test DROP_OLDEST overflow policy."""
        queue: BoundedQueue[int] = BoundedQueue(
            maxsize=2,
            policy=OverflowPolicy.DROP_OLDEST,
        )

        await queue.put(1)
        await queue.put(2)
        await queue.put(3)  # Should drop 1

        assert await queue.get() == 2
        assert await queue.get() == 3

    @pytest.mark.asyncio
    async def test_drop_newest_policy(self) -> None:
        """Test DROP_NEWEST overflow policy."""
        queue: BoundedQueue[int] = BoundedQueue(
            maxsize=2,
            policy=OverflowPolicy.DROP_NEWEST,
        )

        await queue.put(1)
        await queue.put(2)
        result = await queue.put(3)  # Should be dropped

        assert result is False
        assert queue.qsize() == 2

    @pytest.mark.asyncio
    async def test_metrics(self) -> None:
        """Test queue metrics."""
        queue: BoundedQueue[int] = BoundedQueue(maxsize=5)

        await queue.put(1)
        await queue.put(2)
        await queue.get()

        metrics = queue.metrics
        assert metrics.enqueued == 2
        assert metrics.dequeued == 1
        assert metrics.current_size == 1


class TestPriorityQueue:
    """Tests for PriorityQueue."""

    @pytest.mark.asyncio
    async def test_priority_order(self) -> None:
        """Test items are returned in priority order."""
        queue: PriorityQueue[str] = PriorityQueue()

        await queue.put("low", priority=10)
        await queue.put("high", priority=1)
        await queue.put("medium", priority=5)

        assert await queue.get() == "high"
        assert await queue.get() == "medium"
        assert await queue.get() == "low"

    @pytest.mark.asyncio
    async def test_same_priority_fifo(self) -> None:
        """Test FIFO order for same priority."""
        queue: PriorityQueue[str] = PriorityQueue()

        await queue.put("first", priority=1)
        await queue.put("second", priority=1)
        await queue.put("third", priority=1)

        assert await queue.get() == "first"
        assert await queue.get() == "second"
        assert await queue.get() == "third"
