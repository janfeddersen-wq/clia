"""
Main CLIA application class.

This module contains the CliaApp class, which is the central orchestrator
for the entire application. It manages lifecycle, coordinates between
subsystems, and provides the main run loop.

Responsibilities:
    - Initialize all subsystems (config, persistence, tools, agents, CLI)
    - Manage application lifecycle (startup, run, shutdown)
    - Coordinate event flow between components
    - Handle graceful shutdown on signals
"""

from __future__ import annotations

import asyncio
import signal
from contextlib import asynccontextmanager
from pathlib import Path
from typing import TYPE_CHECKING, AsyncIterator

if TYPE_CHECKING:
    from clia.agents.orchestrator import AgentOrchestrator
    from clia.cli.app import CliApplication
    from clia.config.models import Config
    from clia.core.event_bus import EventBus
    from clia.persistence.store import ConversationStore
    from clia.tools.registry import ToolRegistry

__all__ = ["CliaApp"]


class CliaApp:
    """Main CLIA application class.

    This is the central orchestrator that manages the lifecycle of all
    subsystems and coordinates their interactions.

    Attributes:
        config: Application configuration.
        event_bus: Central event bus for inter-component communication.
        store: Conversation persistence store.
        tool_registry: Registry of available tools.
        orchestrator: Agent orchestrator for LLM interactions.
        cli: Terminal UI application.

    Example:
        >>> app = CliaApp(config_path=Path("config.yaml"))
        >>> await app.run()
    """

    def __init__(
        self,
        config_path: Path | None = None,
        debug: bool = False,
        no_color: bool = False,
        yolo_mode: bool = False,
    ) -> None:
        """Initialize the CLIA application.

        Args:
            config_path: Path to configuration file. If None, uses default locations.
            debug: Enable debug mode with verbose logging.
            no_color: Disable colored output.
            yolo_mode: Enable YOLO mode (skip all approval prompts).
        """
        self._config_path = config_path
        self._debug = debug
        self._no_color = no_color
        self._yolo_mode = yolo_mode

        # Initialized during startup
        self._config: Config | None = None
        self._event_bus: EventBus | None = None
        self._store: ConversationStore | None = None
        self._tool_registry: ToolRegistry | None = None
        self._orchestrator: AgentOrchestrator | None = None
        self._cli: CliApplication | None = None

        self._shutdown_event = asyncio.Event()
        self._is_running = False

    @property
    def config(self) -> Config:
        """Get application configuration."""
        if self._config is None:
            raise RuntimeError("Application not initialized")
        return self._config

    @property
    def event_bus(self) -> EventBus:
        """Get event bus."""
        if self._event_bus is None:
            raise RuntimeError("Application not initialized")
        return self._event_bus

    @property
    def store(self) -> ConversationStore:
        """Get conversation store."""
        if self._store is None:
            raise RuntimeError("Application not initialized")
        return self._store

    @property
    def tool_registry(self) -> ToolRegistry:
        """Get tool registry."""
        if self._tool_registry is None:
            raise RuntimeError("Application not initialized")
        return self._tool_registry

    @property
    def orchestrator(self) -> AgentOrchestrator:
        """Get agent orchestrator."""
        if self._orchestrator is None:
            raise RuntimeError("Application not initialized")
        return self._orchestrator

    @property
    def cli(self) -> CliApplication:
        """Get CLI application."""
        if self._cli is None:
            raise RuntimeError("Application not initialized")
        return self._cli

    async def _load_config(self) -> None:
        """Load application configuration."""
        from clia.config.loader import ConfigLoader

        loader = ConfigLoader()
        self._config = await loader.load(self._config_path)

        # Apply CLI overrides
        if self._debug:
            self._config.app.debug = True
        if self._yolo_mode:
            self._config.approval.yolo_mode = True

    async def _init_event_bus(self) -> None:
        """Initialize the event bus."""
        from clia.core.event_bus import EventBus

        self._event_bus = EventBus()

    async def _init_persistence(self) -> None:
        """Initialize persistence layer."""
        from clia.persistence.store import ConversationStore

        self._store = ConversationStore(self.config.persistence)
        await self._store.initialize()

    async def _init_tools(self) -> None:
        """Initialize tool registry."""
        from clia.tools.registry import ToolRegistry

        self._tool_registry = ToolRegistry(
            config=self.config.tools,
            approval_config=self.config.approval,
        )
        await self._tool_registry.discover()

    async def _init_orchestrator(self) -> None:
        """Initialize agent orchestrator."""
        from clia.agents.orchestrator import AgentOrchestrator

        self._orchestrator = AgentOrchestrator(
            config=self.config,
            event_bus=self.event_bus,
            tool_registry=self.tool_registry,
            store=self.store,
        )

    async def _init_cli(self) -> None:
        """Initialize CLI application."""
        from clia.cli.app import CliApplication

        self._cli = CliApplication(
            config=self.config,
            event_bus=self.event_bus,
            orchestrator=self.orchestrator,
            store=self.store,
            no_color=self._no_color,
            debug=self._debug,
        )

    def _setup_signal_handlers(self) -> None:
        """Set up signal handlers for graceful shutdown."""
        loop = asyncio.get_running_loop()

        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, self._sync_signal_handler, sig)

    def _sync_signal_handler(self, sig: signal.Signals) -> None:
        """Synchronous signal handler - must be fast and minimal.
        
        Args:
            sig: The signal received.
        """
        if self._shutdown_event.is_set():
            # Force exit on second signal
            import sys
            sys.exit(1)
        
        # Just set the event, don't create async tasks in signal handler
        self._shutdown_event.set()

    @asynccontextmanager
    async def _lifespan(self) -> AsyncIterator[None]:
        """Manage application lifespan.

        Yields:
            None: After initialization, before shutdown.
        """
        # Startup
        await self._load_config()
        await self._init_event_bus()
        await self._init_persistence()
        await self._init_tools()
        await self._init_orchestrator()
        await self._init_cli()
        self._setup_signal_handlers()

        try:
            yield
        finally:
            # Shutdown
            await self._shutdown()

    async def _shutdown(self) -> None:
        """Perform graceful shutdown."""
        from clia.core.shutdown import GracefulShutdown

        shutdown = GracefulShutdown()

        if self._orchestrator:
            await shutdown.shutdown_component("orchestrator", self._orchestrator.shutdown)

        if self._store:
            await shutdown.shutdown_component("store", self._store.close)

        if self._event_bus:
            await shutdown.shutdown_component("event_bus", self._event_bus.shutdown)

    async def run(self) -> None:
        """Run the application main loop.

        This is the main entry point for running CLIA. It initializes
        all subsystems, starts the CLI, and handles shutdown.
        """
        async with self._lifespan():
            self._is_running = True

            try:
                await self.cli.run(shutdown_event=self._shutdown_event)
            finally:
                self._is_running = False
