"""
Structured logging setup.

This module provides utilities for configuring structured logging.
"""

from __future__ import annotations

import logging
import logging.handlers
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from clia.config.models import LoggingConfig

__all__ = ["setup_logging", "get_logger"]


def setup_logging(
    config: LoggingConfig | None = None,
    level: str = "INFO",
    log_file: Path | None = None,
) -> None:
    """Set up logging configuration.

    Args:
        config: Logging configuration.
        level: Log level.
        log_file: Log file path override.
    """
    # Get configuration values
    if config is not None:
        log_path = log_file or config.file.expanduser()
        log_format = config.format
        max_size = config.max_size_mb * 1024 * 1024
        backup_count = config.backup_count
    else:
        log_path = log_file
        log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        max_size = 10 * 1024 * 1024
        backup_count = 5

    # Create root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level.upper()))

    # Clear existing handlers
    root_logger.handlers.clear()

    # Console handler
    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setLevel(logging.WARNING)  # Only warnings and above to console
    console_handler.setFormatter(logging.Formatter(
        "%(levelname)s: %(message)s"
    ))
    root_logger.addHandler(console_handler)

    # File handler
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = logging.handlers.RotatingFileHandler(
            log_path,
            maxBytes=max_size,
            backupCount=backup_count,
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(logging.Formatter(log_format))
        root_logger.addHandler(file_handler)

    # Set levels for third-party loggers
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("anthropic").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Get a logger with the given name.

    Args:
        name: Logger name.

    Returns:
        Logger instance.
    """
    return logging.getLogger(name)


class StructuredLogger:
    """Logger with structured output support.

    Provides methods for logging with structured data.

    Example:
        >>> logger = StructuredLogger("mymodule")
        >>> logger.info("User logged in", user_id=123, ip="1.2.3.4")
    """

    def __init__(self, name: str) -> None:
        """Initialize the logger.

        Args:
            name: Logger name.
        """
        self._logger = logging.getLogger(name)

    def _format_message(self, message: str, **kwargs: object) -> str:
        """Format message with structured data.

        Args:
            message: Log message.
            **kwargs: Structured data.

        Returns:
            Formatted message.
        """
        if not kwargs:
            return message

        data_parts = [f"{k}={v!r}" for k, v in kwargs.items()]
        return f"{message} | {' '.join(data_parts)}"

    def debug(self, message: str, **kwargs: object) -> None:
        """Log debug message."""
        self._logger.debug(self._format_message(message, **kwargs))

    def info(self, message: str, **kwargs: object) -> None:
        """Log info message."""
        self._logger.info(self._format_message(message, **kwargs))

    def warning(self, message: str, **kwargs: object) -> None:
        """Log warning message."""
        self._logger.warning(self._format_message(message, **kwargs))

    def error(self, message: str, **kwargs: object) -> None:
        """Log error message."""
        self._logger.error(self._format_message(message, **kwargs))

    def exception(self, message: str, **kwargs: object) -> None:
        """Log exception with traceback."""
        self._logger.exception(self._format_message(message, **kwargs))
