"""
Shell execution tool.

This module provides the ShellExecuteTool for running shell commands
with security validations to prevent command injection.
"""

from __future__ import annotations

import asyncio
import os
import re
import shlex
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar

from clia.tools.metadata import (
    Tool,
    ToolMetadata,
    ToolParameter,
    ToolResult,
    ParameterType,
    RiskLevel,
)

if TYPE_CHECKING:
    from clia.config.models import ShellConfig

__all__ = ["ShellExecuteTool", "CommandValidator", "CommandValidationError"]


class CommandValidationError(Exception):
    """Raised when command validation fails."""

    pass


class CommandValidator:
    """Validates shell commands for dangerous patterns.

    This class provides security validation for shell commands to prevent
    command injection attacks and dangerous operations.

    Attributes:
        allowed_commands: Set of allowed command names (empty = all allowed).
        blocked_patterns: Patterns that are always blocked.
    """

    # Dangerous patterns that indicate command injection attempts
    DANGEROUS_PATTERNS: ClassVar[tuple[re.Pattern[str], ...]] = (
        # Command chaining/injection
        re.compile(r"[;&|`$]\s*\("),  # Subshell injection
        re.compile(r"\$\([^)]+\)"),  # Command substitution $()
        re.compile(r"`[^`]+`"),  # Backtick command substitution
        re.compile(r"\|\s*(?:bash|sh|zsh|fish|csh|ksh|dash)"),  # Piping to shell
        re.compile(r"\beval\b"),  # eval command
        re.compile(r"\bexec\b"),  # exec command
        re.compile(r"\bsource\b"),  # source command
        re.compile(r"\b\. +/"),  # dot sourcing
        # File descriptor manipulation
        re.compile(r"\d*[<>]&\d*"),  # File descriptor redirection
        re.compile(r"\d+<>\s"),  # Read-write file descriptor
        # Process manipulation
        re.compile(r"/dev/tcp/"),  # Network redirection
        re.compile(r"/dev/udp/"),  # Network redirection
        re.compile(r"/proc/self/"),  # Process info access
        # Encoding bypass attempts
        re.compile(r"\\x[0-9a-fA-F]{2}"),  # Hex encoding
        re.compile(r"\$'\\[0-9]{3}'"),  # Octal encoding
    )

    # Commands that are inherently dangerous
    DANGEROUS_COMMANDS: ClassVar[frozenset[str]] = frozenset({
        # System modification
        "rm", "rmdir", "mkfs", "dd", "fdisk", "parted",
        "chmod", "chown", "chgrp",
        # System control
        "shutdown", "reboot", "halt", "poweroff", "init",
        "systemctl", "service",
        # User management
        "useradd", "userdel", "usermod", "passwd",
        "adduser", "deluser",
        # Network
        "iptables", "ip6tables", "nft", "ufw",
        # Package management (can install malware)
        "apt", "apt-get", "yum", "dnf", "pacman", "brew",
        "pip", "pip3", "npm", "gem", "cargo", "go",
        # Dangerous utilities
        "curl", "wget",  # Can download and execute
        "nc", "netcat", "ncat",  # Network tools
        "ssh", "scp", "rsync",  # Remote access
        "sudo", "su", "doas", "pkexec",  # Privilege escalation
        "crontab", "at",  # Scheduled execution
        # Interpreters (can execute arbitrary code)
        "python", "python2", "python3",
        "ruby", "perl", "php",
        "node", "nodejs", "deno", "bun",
        "bash", "sh", "zsh", "fish", "csh", "ksh", "dash", "tcsh",
        "powershell", "pwsh",
        # Container/virtualization
        "docker", "podman", "kubectl", "helm",
        # Other dangerous utilities
        "env",  # Can be used to bypass restrictions
        "xargs",  # Can execute commands
        "find",  # With -exec can execute commands
        "nohup", "screen", "tmux",  # Background execution
        "tee",  # Can write to arbitrary files
    })

    def __init__(
        self,
        allowed_commands: set[str] | None = None,
        blocked_commands: set[str] | None = None,
        allow_dangerous: bool = False,
    ) -> None:
        """Initialize the command validator.

        Args:
            allowed_commands: Whitelist of allowed commands. If None, all
                non-dangerous commands are allowed.
            blocked_commands: Additional commands to block.
            allow_dangerous: If True, allow dangerous commands (use with caution!).
        """
        self._allowed_commands = allowed_commands
        self._blocked_commands = blocked_commands or set()
        self._allow_dangerous = allow_dangerous

    def validate(self, command: str) -> None:
        """Validate a shell command.

        Args:
            command: The command string to validate.

        Raises:
            CommandValidationError: If the command is invalid or dangerous.
        """
        if not command or not command.strip():
            raise CommandValidationError("Empty command")

        # Check for dangerous patterns
        for pattern in self.DANGEROUS_PATTERNS:
            if pattern.search(command):
                raise CommandValidationError(
                    f"Command contains dangerous pattern: {pattern.pattern}"
                )

        # Parse command safely to get the base command
        try:
            tokens = shlex.split(command)
        except ValueError as e:
            raise CommandValidationError(f"Invalid command syntax: {e}") from e

        if not tokens:
            raise CommandValidationError("Empty command after parsing")

        # Get the base command (first token, without path)
        base_command = Path(tokens[0]).name

        # Check against blocked commands
        if base_command in self._blocked_commands:
            raise CommandValidationError(f"Command is blocked: {base_command}")

        # Check against dangerous commands
        if not self._allow_dangerous and base_command in self.DANGEROUS_COMMANDS:
            raise CommandValidationError(
                f"Command is considered dangerous: {base_command}. "
                "Use approval workflow or enable allow_dangerous."
            )

        # Check whitelist if specified
        if self._allowed_commands is not None:
            if base_command not in self._allowed_commands:
                raise CommandValidationError(
                    f"Command not in allowed list: {base_command}"
                )

    def sanitize_for_logging(self, command: str) -> str:
        """Sanitize a command for safe logging.

        Args:
            command: The command to sanitize.

        Returns:
            Sanitized command string safe for logging.
        """
        # Truncate long commands
        max_len = 200
        if len(command) > max_len:
            return command[:max_len] + "...[truncated]"

        # Replace potential secrets in common patterns
        sanitized = re.sub(
            r"(password|passwd|secret|token|key|api_key)\s*=\s*\S+",
            r"\1=***",
            command,
            flags=re.IGNORECASE,
        )
        return sanitized


class ShellExecuteTool(Tool):
    """Execute shell commands with security validation."""

    def __init__(
        self,
        config: ShellConfig | None = None,
        allowed_commands: set[str] | None = None,
    ) -> None:
        """Initialize the shell tool.

        Args:
            config: Shell configuration.
            allowed_commands: Optional whitelist of allowed commands.
        """
        self._config = config
        self._validator = CommandValidator(
            allowed_commands=allowed_commands,
            allow_dangerous=False,  # Always validate by default
        )

    @property
    def metadata(self) -> ToolMetadata:
        """Get tool metadata."""
        return ToolMetadata(
            name="shell_execute",
            description="Execute a shell command and return output.",
            parameters=(
                ToolParameter(
                    name="command",
                    type=ParameterType.STRING,
                    description="The shell command to execute.",
                    required=True,
                ),
                ToolParameter(
                    name="cwd",
                    type=ParameterType.STRING,
                    description="Working directory for the command.",
                    required=False,
                ),
                ToolParameter(
                    name="timeout",
                    type=ParameterType.INTEGER,
                    description="Timeout in seconds.",
                    required=False,
                    default=30,
                ),
            ),
            risk_level=RiskLevel.HIGH,
            category="shell",
            tags=("shell", "command", "execute"),
            examples=(
                'shell_execute(command="ls -la")',
                'shell_execute(command="python script.py", cwd="/path/to/project")',
            ),
            returns="Command output (stdout and stderr).",
        )

    async def execute(
        self,
        command: str,
        cwd: str | None = None,
        timeout: int | None = None,
        **kwargs: Any,
    ) -> ToolResult:
        """Execute the shell command.

        Args:
            command: Command to execute.
            cwd: Working directory.
            timeout: Timeout in seconds.
            **kwargs: Additional arguments (ignored).

        Returns:
            ToolResult with command output.
        """
        # Validate command first
        try:
            self._validator.validate(command)
        except CommandValidationError as e:
            return ToolResult.fail(
                f"Command validation failed: {e}",
                command=self._validator.sanitize_for_logging(command),
            )

        # Apply config defaults
        if self._config is not None:
            if cwd is None and self._config.cwd is not None:
                cwd = str(self._config.cwd)
            if timeout is None:
                timeout = self._config.timeout

        timeout = timeout or 30

        try:
            # Resolve working directory
            work_dir = Path(cwd).expanduser().resolve() if cwd else Path.cwd()

            if not work_dir.exists():
                return ToolResult.fail(f"Working directory not found: {cwd}")

            if not work_dir.is_dir():
                return ToolResult.fail(f"Not a directory: {cwd}")

            # Prepare environment with allowlist to prevent secret leakage
            # Only pass safe, necessary environment variables
            SAFE_ENV_VARS = frozenset({
                "PATH", "HOME", "USER", "SHELL", "TERM", "LANG", "LC_ALL",
                "LC_CTYPE", "LC_MESSAGES", "LC_COLLATE",
                "PWD", "OLDPWD", "TMPDIR", "TZ", "EDITOR", "VISUAL",
                "PAGER", "LESS", "COLUMNS", "LINES",
                # Language runtimes (paths only, not tokens)
                "PYTHONPATH", "PYTHONHOME", "PYTHONDONTWRITEBYTECODE",
                "NODE_PATH", "GOPATH", "GOROOT", "CARGO_HOME", "RUSTUP_HOME",
                "JAVA_HOME", "RUBY_HOME", "GEM_HOME",
            })

            env = {k: v for k, v in os.environ.items() if k in SAFE_ENV_VARS}
            if self._config is not None:
                # Only add explicitly configured vars from config
                env.update(self._config.env)

            # Parse command with shlex for safer execution
            # NEVER use shell=True - it bypasses security validation
            try:
                args = shlex.split(command)
            except ValueError as e:
                # DO NOT fall back to shell mode - fail securely
                return ToolResult.fail(
                    f"Command syntax error: {e}. "
                    "Complex shell expressions with unbalanced quotes are not supported "
                    "for security reasons. Please fix the command syntax."
                )

            # Always use exec mode (shell=False) for security
            process = await asyncio.create_subprocess_exec(
                *args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=work_dir,
                env=env,
            )

            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=timeout,
                )
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
                return ToolResult.fail(
                    f"Command timed out after {timeout} seconds",
                    command=self._validator.sanitize_for_logging(command),
                    timeout=True,
                )

            stdout_str = stdout.decode("utf-8", errors="replace")
            stderr_str = stderr.decode("utf-8", errors="replace")

            if process.returncode == 0:
                return ToolResult.ok(
                    stdout_str,
                    command=self._validator.sanitize_for_logging(command),
                    exit_code=process.returncode,
                    stderr=stderr_str if stderr_str else None,
                )
            else:
                return ToolResult.fail(
                    f"Command failed with exit code {process.returncode}",
                    command=self._validator.sanitize_for_logging(command),
                    exit_code=process.returncode,
                    stdout=stdout_str,
                    stderr=stderr_str,
                )

        except Exception as e:
            return ToolResult.fail(
                f"Error executing command: {e}",
                command=self._validator.sanitize_for_logging(command),
            )
