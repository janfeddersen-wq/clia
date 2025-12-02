"""
Tests for clia.core.event_bus module.
"""

from __future__ import annotations

import asyncio

import pytest

from clia.core.event_bus import EventBus, Subscription
from clia.core.events import Event, MessageEvent


class TestEventBus:
    """Tests for EventBus."""

    @pytest.fixture
    def bus(self) -> EventBus:
        """Create an event bus."""
        return EventBus()

    @pytest.mark.asyncio
    async def test_subscribe_and_publish(self, bus: EventBus) -> None:
        """Test subscribing and publishing events."""
        received: list[MessageEvent] = []

        async def handler(event: MessageEvent) -> None:
            received.append(event)

        bus.subscribe(MessageEvent, handler)
        event = MessageEvent(content="Test")
        await bus.publish(event)

        # Give time for dispatch
        await asyncio.sleep(0.1)
        assert len(received) == 1
        assert received[0].content == "Test"

    @pytest.mark.asyncio
    async def test_unsubscribe(self, bus: EventBus) -> None:
        """Test unsubscribing from events."""
        received: list[MessageEvent] = []

        async def handler(event: MessageEvent) -> None:
            received.append(event)

        sub = bus.subscribe(MessageEvent, handler)
        sub.unsubscribe()

        await bus.publish(MessageEvent(content="Test"))
        await asyncio.sleep(0.1)

        assert len(received) == 0

    @pytest.mark.asyncio
    async def test_subscription_as_decorator(self, bus: EventBus) -> None:
        """Test using subscribe as a decorator."""
        received: list[MessageEvent] = []

        @bus.subscribe(MessageEvent)
        async def handler(event: MessageEvent) -> None:
            received.append(event)

        await bus.publish(MessageEvent(content="Decorated"))
        await asyncio.sleep(0.1)

        assert len(received) == 1

    @pytest.mark.asyncio
    async def test_wait_for_event(self, bus: EventBus) -> None:
        """Test waiting for a specific event."""

        async def publish_later() -> None:
            await asyncio.sleep(0.05)
            await bus.publish(MessageEvent(content="Awaited"))

        asyncio.create_task(publish_later())
        event = await bus.wait_for(MessageEvent, timeout=1.0)

        assert event.content == "Awaited"

    @pytest.mark.asyncio
    async def test_wait_for_timeout(self, bus: EventBus) -> None:
        """Test wait_for timeout."""
        with pytest.raises(asyncio.TimeoutError):
            await bus.wait_for(MessageEvent, timeout=0.05)


class TestSubscription:
    """Tests for Subscription."""

    @pytest.mark.asyncio
    async def test_subscription_as_context_manager(self) -> None:
        """Test using subscription as async context manager."""
        bus = EventBus()
        received: list[MessageEvent] = []

        async def handler(event: MessageEvent) -> None:
            received.append(event)

        async with bus.subscribe(MessageEvent, handler) as sub:
            assert sub.active
            await bus.publish(MessageEvent(content="In context"))
            await asyncio.sleep(0.1)

        assert not sub.active
        await bus.publish(MessageEvent(content="After context"))
        await asyncio.sleep(0.1)

        assert len(received) == 1
