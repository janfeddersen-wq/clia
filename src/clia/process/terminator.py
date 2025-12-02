"""
Graceful process termination.

This module provides utilities for gracefully terminating processes.
"""

from __future__ import annotations

import asyncio
import logging
import os
import signal
from typing import TYPE_CHECKING

import psutil

if TYPE_CHECKING:
    pass

__all__ = ["ProcessTerminator"]

logger = logging.getLogger(__name__)


class ProcessTerminator:
    """Handles graceful process termination.

    Provides utilities for terminating processes with escalating signals
    and cleanup of process trees.

    Example:
        >>> terminator = ProcessTerminator()
        >>> await terminator.terminate(pid, graceful_timeout=5)
    """

    def __init__(self, graceful_timeout: int = 5) -> None:
        """Initialize the terminator.

        Args:
            graceful_timeout: Time to wait for graceful shutdown.
        """
        self._graceful_timeout = graceful_timeout

    async def terminate(
        self,
        pid: int,
        graceful_timeout: int | None = None,
    ) -> bool:
        """Terminate a process gracefully.

        Sends SIGTERM first, then SIGKILL if needed.

        Args:
            pid: Process ID.
            graceful_timeout: Time to wait before SIGKILL.

        Returns:
            True if process was terminated.
        """
        timeout = graceful_timeout or self._graceful_timeout

        try:
            process = psutil.Process(pid)
        except psutil.NoSuchProcess:
            return True  # Already dead

        # Try SIGTERM first
        try:
            process.terminate()
        except psutil.NoSuchProcess:
            return True

        # Wait for graceful shutdown
        try:
            await asyncio.wait_for(
                asyncio.get_event_loop().run_in_executor(
                    None,
                    process.wait,
                ),
                timeout=timeout,
            )
            return True
        except asyncio.TimeoutError:
            pass

        # Force kill
        try:
            process.kill()
            process.wait(timeout=1)
            return True
        except psutil.NoSuchProcess:
            return True
        except Exception as e:
            logger.warning(f"Failed to kill process {pid}: {e}")
            return False

    async def terminate_tree(
        self,
        pid: int,
        graceful_timeout: int | None = None,
    ) -> int:
        """Terminate a process and all its children.

        Args:
            pid: Process ID.
            graceful_timeout: Time to wait before SIGKILL.

        Returns:
            Number of processes terminated.
        """
        timeout = graceful_timeout or self._graceful_timeout
        terminated = 0

        try:
            parent = psutil.Process(pid)
            children = parent.children(recursive=True)
        except psutil.NoSuchProcess:
            return 0

        # Terminate children first (bottom-up)
        for child in reversed(children):
            try:
                child.terminate()
                terminated += 1
            except psutil.NoSuchProcess:
                pass

        # Terminate parent
        try:
            parent.terminate()
            terminated += 1
        except psutil.NoSuchProcess:
            pass

        # Wait for all to finish
        await asyncio.sleep(timeout)

        # Kill any remaining
        all_processes = [parent] + children
        for proc in all_processes:
            try:
                if proc.is_running():
                    proc.kill()
            except psutil.NoSuchProcess:
                pass

        return terminated

    async def terminate_by_name(
        self,
        name: str,
        graceful_timeout: int | None = None,
    ) -> int:
        """Terminate all processes with a given name.

        Args:
            name: Process name.
            graceful_timeout: Time to wait before SIGKILL.

        Returns:
            Number of processes terminated.
        """
        terminated = 0

        for proc in psutil.process_iter(["pid", "name"]):
            try:
                if proc.info["name"] == name:
                    if await self.terminate(proc.info["pid"], graceful_timeout):
                        terminated += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

        return terminated

    @staticmethod
    def is_running(pid: int) -> bool:
        """Check if a process is running.

        Args:
            pid: Process ID.

        Returns:
            True if running.
        """
        try:
            return psutil.Process(pid).is_running()
        except psutil.NoSuchProcess:
            return False

    @staticmethod
    def get_children(pid: int) -> list[int]:
        """Get child process IDs.

        Args:
            pid: Parent process ID.

        Returns:
            List of child PIDs.
        """
        try:
            parent = psutil.Process(pid)
            return [child.pid for child in parent.children(recursive=True)]
        except psutil.NoSuchProcess:
            return []
