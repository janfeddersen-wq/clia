"""
Pytest fixtures for CLIA tests.

This module provides shared fixtures for all tests.
"""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path
from typing import AsyncIterator, Iterator

import pytest


# ============================================================================
# Event Loop Fixture
# ============================================================================


@pytest.fixture(scope="session")
def event_loop() -> Iterator[asyncio.AbstractEventLoop]:
    """Create an event loop for the test session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ============================================================================
# Temporary Directory Fixtures
# ============================================================================


@pytest.fixture
def temp_dir() -> Iterator[Path]:
    """Create a temporary directory for tests."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def temp_file(temp_dir: Path) -> Path:
    """Create a temporary file for tests."""
    file_path = temp_dir / "test_file.txt"
    file_path.write_text("Test content")
    return file_path


# ============================================================================
# Configuration Fixtures
# ============================================================================


@pytest.fixture
def default_config() -> dict:
    """Get default configuration dictionary."""
    return {
        "app": {
            "name": "clia-test",
            "debug": True,
        },
        "provider": {
            "name": "anthropic",
            "model": "claude-3-5-sonnet-20241022",
        },
        "persistence": {
            "database_path": ":memory:",
        },
        "approval": {
            "yolo_mode": True,
        },
    }


@pytest.fixture
def config(default_config: dict) -> "Config":
    """Create a Config instance for tests."""
    from clia.config.models import Config

    return Config.model_validate(default_config)


# ============================================================================
# Database Fixtures
# ============================================================================


@pytest.fixture
async def database(temp_dir: Path) -> AsyncIterator["Database"]:
    """Create a test database."""
    from clia.config.models import PersistenceConfig
    from clia.persistence.database import Database

    config = PersistenceConfig(database_path=temp_dir / "test.db")
    db = Database(config)
    await db.initialize()

    yield db

    await db.close()


@pytest.fixture
async def store(temp_dir: Path) -> AsyncIterator["ConversationStore"]:
    """Create a test conversation store."""
    from clia.config.models import PersistenceConfig
    from clia.persistence.store import ConversationStore

    config = PersistenceConfig(database_path=temp_dir / "test.db")
    store = ConversationStore(config)
    await store.initialize()

    yield store

    await store.close()


# ============================================================================
# Event Bus Fixture
# ============================================================================


@pytest.fixture
async def event_bus() -> AsyncIterator["EventBus"]:
    """Create a test event bus."""
    from clia.core.event_bus import EventBus

    bus = EventBus()
    await bus.start()

    yield bus

    await bus.shutdown()


# ============================================================================
# Tool Registry Fixture
# ============================================================================


@pytest.fixture
def tool_registry(config: "Config") -> "ToolRegistry":
    """Create a test tool registry."""
    from clia.tools.registry import ToolRegistry

    return ToolRegistry(config.tools, config.approval)


# ============================================================================
# Mock Fixtures
# ============================================================================


@pytest.fixture
def mock_provider():
    """Create a mock LLM provider."""
    from unittest.mock import AsyncMock, MagicMock

    from clia.providers.base import CompletionResponse, Message

    provider = MagicMock()
    provider.name = "mock"
    provider.model = "mock-model"

    async def mock_complete(*args, **kwargs):
        return CompletionResponse(
            content="Mock response",
            usage={"prompt_tokens": 10, "completion_tokens": 10},
        )

    provider.complete = AsyncMock(side_effect=mock_complete)

    async def mock_stream(*args, **kwargs):
        from clia.providers.base import StreamChunk

        yield StreamChunk(content="Mock ")
        yield StreamChunk(content="response")
        yield StreamChunk(content="", is_final=True, finish_reason="stop")

    provider.stream = mock_stream

    return provider
