"""
Token bucket rate limiter.

This module provides a rate limiter implementation using the token bucket
algorithm. It supports:

- Multiple rate limit tiers (requests/minute, tokens/minute)
- Async waiting for capacity
- Burst handling
- Metrics tracking

Example:
    >>> limiter = RateLimiter(requests_per_minute=60, tokens_per_minute=100000)
    >>> async with limiter.acquire(tokens=1000):
    ...     await make_request()
"""

from __future__ import annotations

import asyncio
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import AsyncIterator

__all__ = [
    "RateLimiter",
    "TokenBucket",
    "RateLimitExceeded",
    "RateLimiterMetrics",
]


class RateLimitExceeded(Exception):
    """Raised when rate limit is exceeded and blocking is disabled.

    Attributes:
        wait_time: Time to wait before retrying.
    """

    def __init__(self, wait_time: float, message: str = "Rate limit exceeded") -> None:
        """Initialize exception.

        Args:
            wait_time: Seconds to wait before retrying.
            message: Error message.
        """
        super().__init__(message)
        self.wait_time = wait_time


@dataclass
class RateLimiterMetrics:
    """Metrics for rate limiter monitoring.

    Attributes:
        total_requests: Total requests made.
        total_tokens: Total tokens consumed.
        blocked_requests: Requests that had to wait.
        rejected_requests: Requests that were rejected.
        total_wait_time: Total time spent waiting.
    """

    total_requests: int = 0
    total_tokens: int = 0
    blocked_requests: int = 0
    rejected_requests: int = 0
    total_wait_time: float = 0.0


class TokenBucket:
    """Token bucket for rate limiting.

    The bucket refills at a constant rate and has a maximum capacity.
    Tokens are consumed when operations are performed.

    Attributes:
        rate: Tokens added per second.
        capacity: Maximum bucket capacity.
        tokens: Current token count.

    Example:
        >>> bucket = TokenBucket(rate=1.0, capacity=60)  # 60 per minute
        >>> if bucket.consume(1):
        ...     print("Request allowed")
    """

    def __init__(self, rate: float, capacity: float) -> None:
        """Initialize the token bucket.

        Args:
            rate: Tokens added per second.
            capacity: Maximum capacity.
        """
        self._rate = rate
        self._capacity = capacity
        self._tokens = capacity
        self._last_update = time.monotonic()
        self._lock = asyncio.Lock()

    @property
    def rate(self) -> float:
        """Get refill rate."""
        return self._rate

    @property
    def capacity(self) -> float:
        """Get maximum capacity."""
        return self._capacity

    @property
    def tokens(self) -> float:
        """Get current token count."""
        self._refill()
        return self._tokens

    def _refill(self) -> None:
        """Refill tokens based on elapsed time."""
        now = time.monotonic()
        elapsed = now - self._last_update
        self._tokens = min(self._capacity, self._tokens + elapsed * self._rate)
        self._last_update = now

    def consume(self, tokens: float = 1.0) -> bool:
        """Try to consume tokens.

        Args:
            tokens: Number of tokens to consume.

        Returns:
            True if tokens were consumed, False if insufficient.
        """
        self._refill()

        if self._tokens >= tokens:
            self._tokens -= tokens
            return True
        return False

    def time_until_available(self, tokens: float = 1.0) -> float:
        """Calculate time until tokens are available.

        Args:
            tokens: Number of tokens needed.

        Returns:
            Seconds until tokens are available (0 if available now).
        """
        self._refill()

        if self._tokens >= tokens:
            return 0.0

        needed = tokens - self._tokens
        return needed / self._rate

    async def wait_and_consume(self, tokens: float = 1.0) -> float:
        """Wait for tokens and consume them.

        Args:
            tokens: Number of tokens to consume.

        Returns:
            Time waited in seconds.
        """
        async with self._lock:
            wait_time = self.time_until_available(tokens)

            if wait_time > 0:
                await asyncio.sleep(wait_time)

            self._refill()
            self._tokens -= tokens

            return wait_time


class RateLimiter:
    """Rate limiter with multiple buckets.

    Supports separate limits for requests and tokens (for LLM APIs).

    Attributes:
        enabled: Whether rate limiting is enabled.
        metrics: Rate limiter metrics.

    Example:
        >>> limiter = RateLimiter(
        ...     requests_per_minute=60,
        ...     tokens_per_minute=100000,
        ... )
        >>> async with limiter.acquire(tokens=500):
        ...     response = await call_llm()
    """

    def __init__(
        self,
        requests_per_minute: int = 60,
        tokens_per_minute: int = 100000,
        enabled: bool = True,
    ) -> None:
        """Initialize the rate limiter.

        Args:
            requests_per_minute: Maximum requests per minute.
            tokens_per_minute: Maximum tokens per minute.
            enabled: Whether rate limiting is enabled.
        """
        self._enabled = enabled

        # Convert per-minute rates to per-second
        request_rate = requests_per_minute / 60.0
        token_rate = tokens_per_minute / 60.0

        # Create buckets with capacity equal to per-minute limit (allows bursting)
        self._request_bucket = TokenBucket(rate=request_rate, capacity=requests_per_minute)
        self._token_bucket = TokenBucket(rate=token_rate, capacity=tokens_per_minute)

        self._metrics = RateLimiterMetrics()

    @property
    def enabled(self) -> bool:
        """Check if rate limiting is enabled."""
        return self._enabled

    @property
    def metrics(self) -> RateLimiterMetrics:
        """Get rate limiter metrics."""
        return self._metrics

    def available_capacity(self) -> tuple[float, float]:
        """Get available capacity.

        Returns:
            Tuple of (request_tokens, api_tokens) available.
        """
        return (self._request_bucket.tokens, self._token_bucket.tokens)

    async def acquire(
        self,
        tokens: int = 0,
        block: bool = True,
    ) -> bool:
        """Acquire rate limit capacity.

        Args:
            tokens: Number of API tokens to consume.
            block: Whether to block until capacity is available.

        Returns:
            True if capacity was acquired.

        Raises:
            RateLimitExceeded: If block=False and capacity unavailable.
        """
        if not self._enabled:
            return True

        # Check request bucket
        request_wait = self._request_bucket.time_until_available(1)

        # Check token bucket (if tokens specified)
        token_wait = 0.0
        if tokens > 0:
            token_wait = self._token_bucket.time_until_available(tokens)

        max_wait = max(request_wait, token_wait)

        if max_wait > 0:
            if not block:
                self._metrics.rejected_requests += 1
                raise RateLimitExceeded(max_wait)

            self._metrics.blocked_requests += 1
            self._metrics.total_wait_time += max_wait
            await asyncio.sleep(max_wait)

        # Consume from buckets
        self._request_bucket.consume(1)
        if tokens > 0:
            self._token_bucket.consume(tokens)

        self._metrics.total_requests += 1
        self._metrics.total_tokens += tokens

        return True

    @asynccontextmanager
    async def acquire_context(
        self,
        tokens: int = 0,
        block: bool = True,
    ) -> AsyncIterator[None]:
        """Context manager for acquiring rate limit capacity.

        Args:
            tokens: Number of API tokens to consume.
            block: Whether to block until capacity is available.

        Yields:
            None after capacity is acquired.

        Example:
            >>> async with limiter.acquire_context(tokens=500):
            ...     response = await call_llm()
        """
        await self.acquire(tokens=tokens, block=block)
        yield

    def reset(self) -> None:
        """Reset rate limiter to full capacity."""
        self._request_bucket._tokens = self._request_bucket._capacity
        self._token_bucket._tokens = self._token_bucket._capacity
        self._request_bucket._last_update = time.monotonic()
        self._token_bucket._last_update = time.monotonic()
