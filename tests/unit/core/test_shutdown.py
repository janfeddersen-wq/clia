"""
Tests for clia.core.shutdown module.
"""

from __future__ import annotations

import asyncio

import pytest

from clia.core.shutdown import GracefulShutdown, ShutdownCoordinator


class TestGracefulShutdown:
    """Tests for GracefulShutdown."""

    @pytest.mark.asyncio
    async def test_shutdown_component_success(self) -> None:
        """Test successful component shutdown."""
        shutdown = GracefulShutdown()

        async def mock_shutdown() -> None:
            await asyncio.sleep(0.01)

        result = await shutdown.shutdown_component("test", mock_shutdown)

        assert result.success
        assert result.component == "test"
        assert result.duration > 0

    @pytest.mark.asyncio
    async def test_shutdown_component_timeout(self) -> None:
        """Test component shutdown timeout."""
        shutdown = GracefulShutdown(default_timeout=0.1)

        async def slow_shutdown() -> None:
            await asyncio.sleep(10)  # Will timeout

        result = await shutdown.shutdown_component("slow", slow_shutdown)

        assert not result.success
        assert isinstance(result.error, TimeoutError)

    @pytest.mark.asyncio
    async def test_shutdown_all(self) -> None:
        """Test shutting down multiple components."""
        shutdown = GracefulShutdown()
        shutdown_order: list[str] = []

        async def make_shutdown(name: str):
            async def fn() -> None:
                shutdown_order.append(name)
            return fn

        components = [
            ("first", await make_shutdown("first")),
            ("second", await make_shutdown("second")),
            ("third", await make_shutdown("third")),
        ]

        results = await shutdown.shutdown_all(components)

        assert len(results) == 3
        assert all(r.success for r in results)
        assert shutdown_order == ["first", "second", "third"]


class TestShutdownCoordinator:
    """Tests for ShutdownCoordinator."""

    @pytest.mark.asyncio
    async def test_register_and_shutdown(self) -> None:
        """Test registering components and shutting down."""
        coordinator = ShutdownCoordinator()
        shutdown_order: list[str] = []

        async def make_shutdown(name: str) -> None:
            shutdown_order.append(name)

        coordinator.register("db", lambda: make_shutdown("db"), priority=10)
        coordinator.register("server", lambda: make_shutdown("server"), priority=0)
        coordinator.register("cache", lambda: make_shutdown("cache"), priority=5)

        results = await coordinator.shutdown()

        assert len(results) == 3
        assert shutdown_order == ["server", "cache", "db"]  # Priority order

    @pytest.mark.asyncio
    async def test_double_shutdown(self) -> None:
        """Test that double shutdown is handled gracefully."""
        coordinator = ShutdownCoordinator()

        async def noop() -> None:
            pass

        coordinator.register("test", noop)

        await coordinator.shutdown()
        results = await coordinator.shutdown()  # Should return empty

        assert results == []
