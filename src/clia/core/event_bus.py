"""
Async event bus implementation.

This module provides a publish-subscribe event bus for decoupled
communication between components. It supports:

- Type-safe event subscriptions
- Async handlers
- Event filtering
- Wildcard subscriptions
- Error handling

Example:
    >>> bus = EventBus()
    >>> @bus.subscribe(MessageEvent)
    ... async def handle_message(event: MessageEvent):
    ...     print(f"Received: {event.content}")
    >>> await bus.publish(MessageEvent(content="Hello"))
"""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from typing import TYPE_CHECKING, Any, Awaitable, Callable, TypeVar
from weakref import WeakSet

if TYPE_CHECKING:
    from clia.core.events import Event, EventType

__all__ = ["EventBus", "Subscription"]

logger = logging.getLogger(__name__)

E = TypeVar("E", bound="Event")
EventHandler = Callable[[E], Awaitable[None]]


class Subscription:
    """Represents an event subscription.

    Subscriptions can be used as context managers for automatic cleanup.

    Attributes:
        event_type: Type of event subscribed to.
        handler: The handler function.
        active: Whether the subscription is active.

    Example:
        >>> async with bus.subscribe(MessageEvent) as sub:
        ...     # Handler is active here
        ...     pass
        >>> # Handler is automatically unsubscribed
    """

    def __init__(
        self,
        bus: EventBus,
        event_type: type[Event],
        handler: EventHandler[Any],
    ) -> None:
        """Initialize subscription.

        Args:
            bus: The event bus.
            event_type: Type of event to subscribe to.
            handler: Handler function.
        """
        self._bus = bus
        self._event_type = event_type
        self._handler = handler
        self._active = True

    @property
    def event_type(self) -> type[Event]:
        """Get event type."""
        return self._event_type

    @property
    def handler(self) -> EventHandler[Any]:
        """Get handler function."""
        return self._handler

    @property
    def active(self) -> bool:
        """Check if subscription is active."""
        return self._active

    def unsubscribe(self) -> None:
        """Unsubscribe this handler."""
        if self._active:
            self._bus.unsubscribe(self)
            self._active = False

    async def __aenter__(self) -> Subscription:
        """Enter async context."""
        return self

    async def __aexit__(self, *args: Any) -> None:
        """Exit async context and unsubscribe."""
        self.unsubscribe()


class EventBus:
    """Async event bus for publish-subscribe communication.

    The event bus allows components to communicate without direct
    dependencies. Publishers emit events, and subscribers receive
    events they're interested in.

    Attributes:
        max_queue_size: Maximum pending events in queue.

    Example:
        >>> bus = EventBus()
        >>> bus.subscribe(MessageEvent, my_handler)
        >>> await bus.publish(MessageEvent(content="Hello"))
    """

    def __init__(self, max_queue_size: int = 1000) -> None:
        """Initialize the event bus.

        Args:
            max_queue_size: Maximum number of pending events.
        """
        self._handlers: dict[type[Event], list[EventHandler[Any]]] = defaultdict(list)
        self._type_handlers: dict[EventType, list[EventHandler[Any]]] = defaultdict(list)
        self._wildcard_handlers: list[EventHandler[Any]] = []
        self._queue: asyncio.Queue[Event] = asyncio.Queue(maxsize=max_queue_size)
        self._running = False
        self._processor_task: asyncio.Task[None] | None = None
        self._pending_tasks: WeakSet[asyncio.Task[Any]] = WeakSet()

    async def start(self) -> None:
        """Start the event bus processor.

        This starts a background task that processes events from the queue.
        """
        if self._running:
            return

        self._running = True
        self._processor_task = asyncio.create_task(
            self._process_events(),
            name="event-bus-processor",
        )

    async def shutdown(self) -> None:
        """Shutdown the event bus.

        Waits for pending events to be processed before stopping.
        """
        self._running = False

        if self._processor_task:
            self._processor_task.cancel()
            try:
                await self._processor_task
            except asyncio.CancelledError:
                pass

        # Wait for pending handler tasks
        if self._pending_tasks:
            await asyncio.gather(*self._pending_tasks, return_exceptions=True)

    def subscribe(
        self,
        event_type: type[E],
        handler: EventHandler[E] | None = None,
    ) -> Subscription | Callable[[EventHandler[E]], Subscription]:
        """Subscribe to an event type.

        Can be used as a decorator or called directly.

        Args:
            event_type: Type of event to subscribe to.
            handler: Handler function (optional if used as decorator).

        Returns:
            Subscription object or decorator.

        Example:
            >>> # As decorator
            >>> @bus.subscribe(MessageEvent)
            ... async def handler(event): ...

            >>> # Direct call
            >>> sub = bus.subscribe(MessageEvent, handler)
        """
        if handler is None:
            # Used as decorator
            def decorator(fn: EventHandler[E]) -> Subscription:
                return self._add_subscription(event_type, fn)

            return decorator

        return self._add_subscription(event_type, handler)

    def _add_subscription(
        self,
        event_type: type[E],
        handler: EventHandler[E],
    ) -> Subscription:
        """Add a subscription.

        Args:
            event_type: Event type.
            handler: Handler function.

        Returns:
            Subscription object.
        """
        self._handlers[event_type].append(handler)
        return Subscription(self, event_type, handler)

    def subscribe_all(self, handler: EventHandler[Any]) -> Subscription:
        """Subscribe to all events.

        Args:
            handler: Handler function.

        Returns:
            Subscription object.
        """
        from clia.core.events import Event

        self._wildcard_handlers.append(handler)
        return Subscription(self, Event, handler)

    def unsubscribe(self, subscription: Subscription) -> None:
        """Unsubscribe a handler.

        Args:
            subscription: The subscription to remove.
        """
        event_type = subscription.event_type
        handler = subscription.handler

        if handler in self._handlers.get(event_type, []):
            self._handlers[event_type].remove(handler)

        if handler in self._wildcard_handlers:
            self._wildcard_handlers.remove(handler)

    async def publish(self, event: Event) -> None:
        """Publish an event.

        If the event bus processor is running, events are queued.
        Otherwise, they are dispatched immediately.

        Args:
            event: The event to publish.
        """
        if self._running:
            await self._queue.put(event)
        else:
            await self._dispatch(event)

    def publish_sync(self, event: Event) -> None:
        """Publish an event synchronously (non-blocking).

        Creates a task to publish the event.

        Args:
            event: The event to publish.
        """
        asyncio.create_task(self.publish(event))

    async def _process_events(self) -> None:
        """Process events from the queue."""
        while self._running:
            try:
                event = await asyncio.wait_for(
                    self._queue.get(),
                    timeout=0.1,
                )
                await self._dispatch(event)
                self._queue.task_done()
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception(f"Error processing event: {e}")

    async def _dispatch(self, event: Event) -> None:
        """Dispatch an event to handlers.

        Args:
            event: The event to dispatch.
        """
        handlers: list[EventHandler[Any]] = []

        # Get type-specific handlers
        handlers.extend(self._handlers.get(type(event), []))

        # Get handlers for parent types
        for event_type, type_handlers in self._handlers.items():
            if event_type is not type(event) and isinstance(event, event_type):
                handlers.extend(type_handlers)

        # Add wildcard handlers
        handlers.extend(self._wildcard_handlers)

        # Dispatch to all handlers with proper error handling
        for handler in handlers:
            task = asyncio.create_task(
                self._safe_handler_call(handler, event),
                name=f"handler-{handler.__name__}-{event.id[:8]}",
            )
            self._pending_tasks.add(task)
            task.add_done_callback(self._pending_tasks.discard)

    async def _safe_handler_call(
        self,
        handler: EventHandler[Any],
        event: Event,
    ) -> None:
        """Safely call an event handler with exception handling.

        Args:
            handler: The handler function to call.
            event: The event to pass to the handler.
        """
        try:
            await handler(event)
        except asyncio.CancelledError:
            # Re-raise cancellation - don't suppress it
            raise
        except Exception as e:
            logger.exception(
                f"Handler {handler.__name__} failed for event {event.id}: {e}"
            )

    async def wait_for(
        self,
        event_type: type[E],
        timeout: float | None = None,
        predicate: Callable[[E], bool] | None = None,
    ) -> E:
        """Wait for a specific event.

        Args:
            event_type: Type of event to wait for.
            timeout: Maximum time to wait.
            predicate: Optional filter function.

        Returns:
            The matching event.

        Raises:
            asyncio.TimeoutError: If timeout is reached.
        """
        result_event: asyncio.Future[E] = asyncio.Future()

        async def handler(event: E) -> None:
            if predicate is None or predicate(event):
                if not result_event.done():
                    result_event.set_result(event)

        sub = self.subscribe(event_type, handler)

        try:
            return await asyncio.wait_for(result_event, timeout=timeout)
        finally:
            sub.unsubscribe()
