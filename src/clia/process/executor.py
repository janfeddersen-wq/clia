"""
Async subprocess executor.

This module provides async subprocess execution with streaming output.
"""

from __future__ import annotations

import asyncio
import os
import shlex
import signal
from dataclasses import dataclass, field
from pathlib import Path
from typing import AsyncIterator

from clia.tools.builtin.shell import CommandValidator, CommandValidationError

__all__ = ["ProcessExecutor", "ProcessResult"]


@dataclass
class ProcessResult:
    """Result of a process execution.

    Attributes:
        exit_code: Process exit code.
        stdout: Standard output.
        stderr: Standard error.
        timed_out: Whether process timed out.
        killed: Whether process was killed.
    """

    exit_code: int
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False
    killed: bool = False

    @property
    def success(self) -> bool:
        """Check if process succeeded."""
        return self.exit_code == 0 and not self.timed_out and not self.killed


class ProcessExecutor:
    """Async subprocess executor.

    Provides async process execution with streaming output support.

    Example:
        >>> executor = ProcessExecutor()
        >>> result = await executor.run("ls -la", timeout=30)
        >>> if result.success:
        ...     print(result.stdout)
    """

    def __init__(
        self,
        default_timeout: int = 30,
        default_cwd: Path | None = None,
        env: dict[str, str] | None = None,
        validate_commands: bool = True,
    ) -> None:
        """Initialize the executor.

        Args:
            default_timeout: Default timeout in seconds.
            default_cwd: Default working directory.
            env: Additional environment variables.
            validate_commands: Whether to validate commands for security.
        """
        self._default_timeout = default_timeout
        self._default_cwd = default_cwd
        self._env = env or {}
        self._validate_commands = validate_commands
        self._validator = CommandValidator() if validate_commands else None

    async def run(
        self,
        command: str,
        cwd: Path | None = None,
        timeout: int | None = None,
        env: dict[str, str] | None = None,
    ) -> ProcessResult:
        """Run a command and wait for completion.

        Args:
            command: Command to run.
            cwd: Working directory.
            timeout: Timeout in seconds.
            env: Additional environment variables.

        Returns:
            ProcessResult.
        """
        cwd = cwd or self._default_cwd or Path.cwd()
        timeout = timeout or self._default_timeout

        # Validate command if enabled
        if self._validator:
            try:
                self._validator.validate(command)
            except CommandValidationError as e:
                return ProcessResult(
                    exit_code=-1,
                    stderr=f"Command validation failed: {e}",
                )

        # Parse command with shlex - fail if malformed
        try:
            args = shlex.split(command)
        except ValueError as e:
            return ProcessResult(
                exit_code=-1,
                stderr=f"Command syntax error: {e}",
            )

        # Prepare safe environment (allowlist approach)
        SAFE_ENV_VARS = frozenset({
            "PATH", "HOME", "USER", "SHELL", "TERM", "LANG", "LC_ALL",
            "PWD", "TMPDIR", "TZ",
        })
        process_env = {k: v for k, v in os.environ.items() if k in SAFE_ENV_VARS}
        process_env.update(self._env)
        if env:
            process_env.update(env)

        try:
            # Use exec mode (shell=False) for security
            process = await asyncio.create_subprocess_exec(
                *args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
                env=process_env,
            )

            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=timeout,
                )

                return ProcessResult(
                    exit_code=process.returncode or 0,
                    stdout=stdout.decode("utf-8", errors="replace"),
                    stderr=stderr.decode("utf-8", errors="replace"),
                )

            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
                return ProcessResult(
                    exit_code=-1,
                    timed_out=True,
                )

        except Exception as e:
            return ProcessResult(
                exit_code=-1,
                stderr=str(e),
            )

    async def stream(
        self,
        command: str,
        cwd: Path | None = None,
        timeout: int | None = None,
    ) -> AsyncIterator[str]:
        """Run a command and stream output.

        Args:
            command: Command to run.
            cwd: Working directory.
            timeout: Timeout in seconds.

        Yields:
            Output lines.
        """
        cwd = cwd or self._default_cwd or Path.cwd()
        timeout = timeout or self._default_timeout

        # Validate command if enabled
        if self._validator:
            try:
                self._validator.validate(command)
            except CommandValidationError as e:
                yield f"[Error] Command validation failed: {e}\n"
                return

        # Parse command with shlex
        try:
            args = shlex.split(command)
        except ValueError as e:
            yield f"[Error] Command syntax error: {e}\n"
            return

        # Safe environment
        SAFE_ENV_VARS = frozenset({
            "PATH", "HOME", "USER", "SHELL", "TERM", "LANG", "LC_ALL",
            "PWD", "TMPDIR", "TZ",
        })
        process_env = {k: v for k, v in os.environ.items() if k in SAFE_ENV_VARS}
        process_env.update(self._env)

        process = await asyncio.create_subprocess_exec(
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            cwd=cwd,
            env=process_env,
        )

        try:
            if process.stdout is None:
                return

            while True:
                try:
                    line = await asyncio.wait_for(
                        process.stdout.readline(),
                        timeout=timeout,
                    )

                    if not line:
                        break

                    yield line.decode("utf-8", errors="replace")

                except asyncio.TimeoutError:
                    process.kill()
                    yield "\n[Timed out]\n"
                    break

        finally:
            if process.returncode is None:
                process.kill()
            await process.wait()

    async def run_interactive(
        self,
        command: str,
        cwd: Path | None = None,
    ) -> int:
        """Run an interactive command.

        Args:
            command: Command to run.
            cwd: Working directory.

        Returns:
            Exit code (-1 if validation fails).
        """
        cwd = cwd or self._default_cwd or Path.cwd()

        # Validate command if enabled
        if self._validator:
            try:
                self._validator.validate(command)
            except CommandValidationError:
                return -1

        # Parse command with shlex
        try:
            args = shlex.split(command)
        except ValueError:
            return -1

        process = await asyncio.create_subprocess_exec(
            *args,
            cwd=cwd,
        )

        await process.wait()
        return process.returncode or 0
