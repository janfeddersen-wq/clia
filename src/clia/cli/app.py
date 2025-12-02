"""
Prompt-toolkit CLI application.

This module provides the main CLI application class.
"""

from __future__ import annotations

import asyncio
import logging
import traceback
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from clia.agents.orchestrator import AgentOrchestrator
    from clia.config.models import Config
    from clia.core.event_bus import EventBus
    from clia.persistence.store import ConversationStore
    from clia.tools.approval.manager import ApprovalRequest, ApprovalResponse

__all__ = ["CliApplication"]

logger = logging.getLogger(__name__)


class CliApplication:
    """Main CLI application.

    Manages the terminal UI using prompt-toolkit.

    Attributes:
        is_running: Whether the application is running.

    Example:
        >>> app = CliApplication(config, event_bus, orchestrator)
        >>> await app.run(shutdown_event)
    """

    def __init__(
        self,
        config: Config,
        event_bus: EventBus,
        orchestrator: AgentOrchestrator,
        store: ConversationStore | None = None,
        no_color: bool = False,
        debug: bool = False,
    ) -> None:
        """Initialize the CLI application.

        Args:
            config: Application configuration.
            event_bus: Event bus.
            orchestrator: Agent orchestrator.
            store: Conversation store.
            no_color: Disable colors.
            debug: Enable debug mode for verbose errors.
        """
        self._config = config
        self._event_bus = event_bus
        self._orchestrator = orchestrator
        self._store = store
        self._no_color = no_color
        self._debug = debug
        self._is_running = False
        self._command_handler: Any = None

    @property
    def is_running(self) -> bool:
        """Check if application is running."""
        return self._is_running

    async def _prompt_approval(
        self,
        request: ApprovalRequest,
    ) -> ApprovalResponse:
        """Prompt user for tool approval.

        Args:
            request: Approval request.

        Returns:
            ApprovalResponse with user decision.
        """
        from clia.tools.approval.manager import ApprovalResponse

        if self._command_handler and self._command_handler.yolo_mode:
            return ApprovalResponse(approved=True, reason="YOLO mode")

        from clia.cli.output_handler import OutputHandler
        output = OutputHandler(self._config.cli, self._no_color)

        output.print_warning(f"\nTool approval required: {request.tool_name}")
        output.print(f"  Risk level: {request.risk_level}")
        output.print(f"  Reason: {request.reason}")
        output.print(f"  Arguments: {request.arguments}")
        output.print("")

        try:
            from prompt_toolkit import prompt
            response = prompt("Allow? [y/n/a(lways)/N(ever)]: ").strip().lower()

            if response in ("y", "yes"):
                return ApprovalResponse(approved=True, reason="User approved")
            elif response in ("a", "always"):
                return ApprovalResponse(approved=True, reason="User approved", remember=True)
            elif response in ("never",):
                return ApprovalResponse(approved=False, reason="User denied", remember=True)
            else:
                return ApprovalResponse(approved=False, reason="User denied")

        except (EOFError, KeyboardInterrupt):
            return ApprovalResponse(approved=False, reason="Cancelled")

    async def run(self, shutdown_event: asyncio.Event) -> None:
        """Run the CLI application.

        Args:
            shutdown_event: Event to signal shutdown.
        """
        from clia.cli.input_handler import InputHandler
        from clia.cli.output_handler import OutputHandler
        from clia.cli.commands import CommandHandler
        from clia.cli.completion import CliaCompleter
        from clia.providers.base import ProviderError

        self._is_running = True

        history_file = self._config.cli.history_file.expanduser()
        input_handler = InputHandler(self._config.cli, self._no_color)
        output_handler = OutputHandler(self._config.cli, self._no_color)

        self._command_handler = CommandHandler(
            orchestrator=self._orchestrator,
            output_handler=output_handler,
            config=self._config,
            store=self._store,
            history_file=history_file,
        )

        try:
            await self._orchestrator.initialize()
            await self._orchestrator.start_session("default")
        except Exception as e:
            output_handler.print_error(f"Failed to initialize: {e}")
            if self._debug:
                output_handler.print(traceback.format_exc())
            return

        output_handler.print_welcome()

        try:
            while self._is_running and not shutdown_event.is_set():
                try:
                    user_input = await input_handler.get_input()

                    if user_input is None or user_input == "":
                        continue

                    if user_input.startswith("/"):
                        should_exit = await self._command_handler.handle(user_input)
                        if should_exit:
                            break
                        continue

                    output_handler.print_thinking()

                    try:
                        response = await self._orchestrator.process_message(user_input)
                        output_handler.print_response(response)

                        if response.tool_calls:
                            output_handler.print_tool_calls(response.tool_calls)

                    except ProviderError as e:
                        output_handler.print_error(f"Provider error: {e}")
                        if self._debug:
                            output_handler.print(traceback.format_exc())
                    except Exception as e:
                        output_handler.print_error(f"Error: {e}")
                        if self._debug:
                            output_handler.print(traceback.format_exc())
                        logger.exception("Error processing message")

                except KeyboardInterrupt:
                    output_handler.print_info("\nUse /exit or Ctrl+D to quit.")
                except EOFError:
                    break

        finally:
            self._is_running = False
            output_handler.print_goodbye()

    async def shutdown(self) -> None:
        """Shutdown the CLI application."""
        self._is_running = False
