"""
PTY handling with pexpect.

This module provides PTY (pseudo-terminal) handling for interactive processes.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, AsyncIterator

if TYPE_CHECKING:
    pass

__all__ = ["PtyHandler", "PtySession"]

logger = logging.getLogger(__name__)


class PtySession:
    """An interactive PTY session.

    Attributes:
        is_alive: Whether the session is still running.
    """

    def __init__(self, process: object) -> None:
        """Initialize the session.

        Args:
            process: Pexpect process.
        """
        self._process = process
        self._closed = False

    @property
    def is_alive(self) -> bool:
        """Check if session is alive."""
        if self._closed:
            return False
        # Check pexpect process
        return hasattr(self._process, "isalive") and self._process.isalive()

    async def send(self, text: str) -> None:
        """Send text to the process.

        Args:
            text: Text to send.
        """
        if not self.is_alive:
            raise RuntimeError("Session is not alive")

        await asyncio.get_event_loop().run_in_executor(
            None,
            self._process.send,
            text,
        )

    async def sendline(self, line: str) -> None:
        """Send a line to the process.

        Args:
            line: Line to send.
        """
        if not self.is_alive:
            raise RuntimeError("Session is not alive")

        await asyncio.get_event_loop().run_in_executor(
            None,
            self._process.sendline,
            line,
        )

    async def expect(
        self,
        patterns: list[str],
        timeout: int = 30,
    ) -> int:
        """Wait for a pattern.

        Args:
            patterns: Patterns to match.
            timeout: Timeout in seconds.

        Returns:
            Index of matched pattern.
        """
        if not self.is_alive:
            raise RuntimeError("Session is not alive")

        import pexpect

        try:
            index = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self._process.expect(patterns, timeout=timeout),
            )
            return index
        except pexpect.TIMEOUT:
            raise asyncio.TimeoutError("Expect timed out")
        except pexpect.EOF:
            raise EOFError("Process ended")

    async def read_output(self) -> str:
        """Read available output.

        Returns:
            Output text.
        """
        if not self.is_alive:
            return ""

        return await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: self._process.before.decode("utf-8", errors="replace")
            if self._process.before
            else "",
        )

    async def close(self) -> int:
        """Close the session.

        Returns:
            Exit code.
        """
        if self._closed:
            return 0

        self._closed = True

        if hasattr(self._process, "close"):
            self._process.close(force=True)

        return self._process.exitstatus or 0


class PtyHandler:
    """Handles PTY sessions.

    Provides utilities for managing interactive PTY processes.

    Example:
        >>> handler = PtyHandler()
        >>> session = await handler.spawn("bash")
        >>> await session.sendline("ls")
        >>> output = await session.read_output()
    """

    def __init__(self, default_timeout: int = 30) -> None:
        """Initialize the handler.

        Args:
            default_timeout: Default timeout.
        """
        self._default_timeout = default_timeout

    async def spawn(
        self,
        command: str,
        timeout: int | None = None,
    ) -> PtySession:
        """Spawn a PTY process.

        Args:
            command: Command to run.
            timeout: Timeout.

        Returns:
            PtySession.
        """
        try:
            import pexpect
        except ImportError:
            raise RuntimeError(
                "pexpect not installed. Install with: pip install pexpect"
            )

        timeout = timeout or self._default_timeout

        process = await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: pexpect.spawn(command, timeout=timeout),
        )

        return PtySession(process)

    async def run_expect_script(
        self,
        command: str,
        interactions: list[tuple[str, str]],
        timeout: int | None = None,
    ) -> str:
        """Run a command with expected interactions.

        Args:
            command: Command to run.
            interactions: List of (expect, send) tuples.
            timeout: Timeout.

        Returns:
            Final output.
        """
        session = await self.spawn(command, timeout)

        try:
            for expect, send in interactions:
                await session.expect([expect])
                await session.sendline(send)

            return await session.read_output()

        finally:
            await session.close()
