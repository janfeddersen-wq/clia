"""
Tests for clia.core.rate_limiter module.
"""

from __future__ import annotations

import asyncio
import time

import pytest

from clia.core.rate_limiter import RateLimiter, RateLimitExceeded, TokenBucket


class TestTokenBucket:
    """Tests for TokenBucket."""

    def test_initial_capacity(self) -> None:
        """Test bucket starts at full capacity."""
        bucket = TokenBucket(rate=1.0, capacity=10.0)
        assert bucket.tokens == 10.0

    def test_consume(self) -> None:
        """Test consuming tokens."""
        bucket = TokenBucket(rate=1.0, capacity=10.0)
        assert bucket.consume(5.0) is True
        assert bucket.tokens == 5.0

    def test_consume_insufficient(self) -> None:
        """Test consuming more than available."""
        bucket = TokenBucket(rate=1.0, capacity=10.0)
        bucket.consume(8.0)
        assert bucket.consume(5.0) is False

    def test_refill(self) -> None:
        """Test token refill over time."""
        bucket = TokenBucket(rate=10.0, capacity=10.0)  # 10 tokens/sec
        bucket.consume(10.0)  # Empty the bucket
        time.sleep(0.1)  # Wait 100ms
        assert bucket.tokens >= 0.9  # Should have ~1 token


class TestRateLimiter:
    """Tests for RateLimiter."""

    @pytest.mark.asyncio
    async def test_acquire(self) -> None:
        """Test acquiring rate limit capacity."""
        limiter = RateLimiter(
            requests_per_minute=60,
            tokens_per_minute=1000,
        )
        assert await limiter.acquire(tokens=10) is True

    @pytest.mark.asyncio
    async def test_disabled(self) -> None:
        """Test disabled rate limiter."""
        limiter = RateLimiter(enabled=False)
        assert await limiter.acquire(tokens=1000000) is True

    @pytest.mark.asyncio
    async def test_rate_limit_exceeded_no_block(self) -> None:
        """Test RateLimitExceeded when blocking disabled."""
        limiter = RateLimiter(
            requests_per_minute=1,
            tokens_per_minute=1,
        )

        await limiter.acquire()  # Use the one allowed request

        with pytest.raises(RateLimitExceeded):
            await limiter.acquire(block=False)

    @pytest.mark.asyncio
    async def test_metrics(self) -> None:
        """Test rate limiter metrics."""
        limiter = RateLimiter()

        await limiter.acquire(tokens=100)
        await limiter.acquire(tokens=200)

        assert limiter.metrics.total_requests == 2
        assert limiter.metrics.total_tokens == 300
