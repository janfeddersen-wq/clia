"""
Configuration hot-reload with watchdog.

This module provides hot-reload functionality for configuration files.
When a watched config file changes, the configuration is automatically
reloaded and subscribers are notified.

Example:
    >>> watcher = ConfigWatcher(loader, event_bus)
    >>> await watcher.start([Path("config.yaml")])
    >>> # Config will auto-reload on file changes
    >>> await watcher.stop()
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import TYPE_CHECKING, Callable

from watchdog.events import FileSystemEventHandler, FileModifiedEvent
from watchdog.observers import Observer

if TYPE_CHECKING:
    from clia.config.loader import ConfigLoader
    from clia.config.models import Config
    from clia.core.event_bus import EventBus

__all__ = [
    "ConfigWatcher",
    "ConfigChangeHandler",
]

logger = logging.getLogger(__name__)


class ConfigChangeHandler(FileSystemEventHandler):
    """Watchdog event handler for config file changes.

    Debounces rapid changes and triggers reload callback.
    """

    def __init__(
        self,
        watched_paths: list[Path],
        callback: Callable[[Path], None],
        debounce_seconds: float = 0.5,
    ) -> None:
        """Initialize the handler.

        Args:
            watched_paths: Paths to watch.
            callback: Callback when file changes.
            debounce_seconds: Debounce interval.
        """
        super().__init__()
        self._watched_paths = {p.resolve() for p in watched_paths}
        self._callback = callback
        self._debounce_seconds = debounce_seconds
        self._pending: dict[Path, asyncio.TimerHandle] = {}
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        """Set the event loop for async callbacks.

        Args:
            loop: The event loop.
        """
        self._loop = loop

    def on_modified(self, event: FileModifiedEvent) -> None:  # type: ignore[override]
        """Handle file modification events.

        Args:
            event: The file system event.
        """
        if event.is_directory:
            return

        path = Path(event.src_path).resolve()

        if path not in self._watched_paths:
            return

        if self._loop is None:
            return

        # Cancel pending callback for this path
        if path in self._pending:
            self._pending[path].cancel()

        # Schedule debounced callback
        handle = self._loop.call_later(
            self._debounce_seconds,
            lambda: self._callback(path),
        )
        self._pending[path] = handle


class ConfigWatcher:
    """Watches configuration files for changes and triggers reload.

    Uses watchdog for efficient file system monitoring and debounces
    rapid changes to avoid excessive reloads.

    Attributes:
        is_running: Whether the watcher is active.
        watched_paths: List of watched paths.

    Example:
        >>> watcher = ConfigWatcher(loader, event_bus)
        >>> await watcher.start([Path("~/.config/clia/config.yaml")])
        >>> # Changes to config.yaml will trigger reload
        >>> await watcher.stop()
    """

    def __init__(
        self,
        loader: ConfigLoader,
        event_bus: EventBus | None = None,
        debounce_seconds: float = 0.5,
    ) -> None:
        """Initialize the config watcher.

        Args:
            loader: Config loader to use for reloading.
            event_bus: Event bus for publishing reload events.
            debounce_seconds: Debounce interval for changes.
        """
        self._loader = loader
        self._event_bus = event_bus
        self._debounce_seconds = debounce_seconds

        self._observer: Observer | None = None
        self._handler: ConfigChangeHandler | None = None
        self._watched_paths: list[Path] = []
        self._current_config: Config | None = None
        self._callbacks: list[Callable[[Config, list[str]], None]] = []
        self._is_running = False

    @property
    def is_running(self) -> bool:
        """Check if watcher is running."""
        return self._is_running

    @property
    def watched_paths(self) -> list[Path]:
        """Get list of watched paths."""
        return self._watched_paths.copy()

    def on_reload(self, callback: Callable[[Config, list[str]], None]) -> None:
        """Register a reload callback.

        Args:
            callback: Function called with (new_config, changed_keys).
        """
        self._callbacks.append(callback)

    async def start(
        self,
        paths: list[Path],
        initial_config: Config | None = None,
    ) -> None:
        """Start watching configuration files.

        Args:
            paths: Paths to watch.
            initial_config: Current configuration.
        """
        if self._is_running:
            return

        self._watched_paths = [p.expanduser().resolve() for p in paths]
        self._current_config = initial_config

        # Create handler
        self._handler = ConfigChangeHandler(
            watched_paths=self._watched_paths,
            callback=self._on_file_changed,
            debounce_seconds=self._debounce_seconds,
        )
        self._handler.set_loop(asyncio.get_running_loop())

        # Create and start observer
        self._observer = Observer()

        # Watch parent directories of config files
        watched_dirs: set[Path] = set()
        for path in self._watched_paths:
            if path.parent not in watched_dirs:
                self._observer.schedule(
                    self._handler,
                    str(path.parent),
                    recursive=False,
                )
                watched_dirs.add(path.parent)

        self._observer.start()
        self._is_running = True

        logger.info(f"Config watcher started for {len(self._watched_paths)} paths")

    async def stop(self) -> None:
        """Stop watching configuration files."""
        if not self._is_running:
            return

        if self._observer:
            self._observer.stop()
            self._observer.join(timeout=5.0)
            self._observer = None

        self._handler = None
        self._is_running = False

        logger.info("Config watcher stopped")

    def _on_file_changed(self, path: Path) -> None:
        """Handle file change (called from watchdog thread).

        Args:
            path: Path that changed.
        """
        asyncio.create_task(self._reload_config(path))

    async def _reload_config(self, changed_path: Path) -> None:
        """Reload configuration after file change.

        Args:
            changed_path: Path that triggered the reload.
        """
        logger.info(f"Config file changed: {changed_path}")

        try:
            # Reload configuration
            new_config = await self._loader.load()

            # Find changed keys
            changed_keys: list[str] = []
            if self._current_config is not None:
                changed_keys = self._loader.get_changed_keys(
                    self._current_config,
                    new_config,
                )

            # Update current config
            old_config = self._current_config
            self._current_config = new_config

            # Notify callbacks
            for callback in self._callbacks:
                try:
                    callback(new_config, changed_keys)
                except Exception as e:
                    logger.exception(f"Error in reload callback: {e}")

            # Publish event
            if self._event_bus is not None:
                from clia.core.events import ConfigReloadEvent

                event = ConfigReloadEvent(changed_keys=tuple(changed_keys))
                await self._event_bus.publish(event)

            logger.info(f"Config reloaded, {len(changed_keys)} keys changed")

        except Exception as e:
            logger.exception(f"Error reloading config: {e}")
