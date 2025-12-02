"""
Tests for clia.persistence.database module.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from clia.config.models import PersistenceConfig
from clia.persistence.database import Database


class TestDatabase:
    """Tests for Database."""

    @pytest.mark.asyncio
    async def test_initialize(self, temp_dir: Path) -> None:
        """Test database initialization."""
        config = PersistenceConfig(database_path=temp_dir / "test.db")
        db = Database(config)

        await db.initialize()
        assert db.is_initialized
        assert db.path.exists()

        await db.close()

    @pytest.mark.asyncio
    async def test_execute(self, temp_dir: Path) -> None:
        """Test executing SQL."""
        config = PersistenceConfig(database_path=temp_dir / "test.db")
        db = Database(config)
        await db.initialize()

        await db.execute("CREATE TABLE test (id INTEGER PRIMARY KEY, name TEXT)")
        await db.execute("INSERT INTO test (name) VALUES (?)", ("Alice",))

        row = await db.fetchone("SELECT name FROM test WHERE id = 1")
        assert row[0] == "Alice"

        await db.close()

    @pytest.mark.asyncio
    async def test_transaction(self, temp_dir: Path) -> None:
        """Test transaction context manager."""
        config = PersistenceConfig(database_path=temp_dir / "test.db")
        db = Database(config)
        await db.initialize()

        await db.execute("CREATE TABLE test (id INTEGER PRIMARY KEY)")

        async with db.transaction() as conn:
            await conn.execute("INSERT INTO test (id) VALUES (1)")
            await conn.execute("INSERT INTO test (id) VALUES (2)")

        rows = await db.fetchall("SELECT * FROM test")
        assert len(rows) == 2

        await db.close()
