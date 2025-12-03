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
        self._ui: Any = None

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

        if self._ui:
            self._ui.append_output(f"\n⚠ Tool approval required: {request.tool_name}")
            self._ui.append_output(f"  Risk level: {request.risk_level}")
            self._ui.append_output(f"  Reason: {request.reason}")
            self._ui.append_output(f"  Arguments: {request.arguments}")
            self._ui.append_output("Allow? [y/n/a(lways)/N(ever)]: ")

        try:
            from prompt_toolkit import prompt
            response = prompt("").strip().lower()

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
        from clia.cli.status_bar import StatusBar
        from clia.cli.ui import TerminalUI
        from clia.cli.commands import CommandHandler
        from clia.cli.output_handler import OutputHandler
        from clia.providers.base import ProviderError

        self._is_running = True

        status_bar = StatusBar(no_color=self._no_color)
        status_bar.update(
            agent="main",
            model=self._config.provider.model,
            max_context=200000,
        )

        self._ui = TerminalUI(status_bar=status_bar, no_color=self._no_color)
        output_handler = OutputHandler(self._config.cli, self._no_color)

        history_file = self._config.cli.history_file.expanduser()
        self._command_handler = CommandHandler(
            orchestrator=self._orchestrator,
            output_handler=output_handler,
            config=self._config,
            store=self._store,
            history_file=history_file,
            ui=self._ui,
        )

        try:
            await self._orchestrator.initialize()
            await self._orchestrator.start_session("default")
        except Exception as e:
            print(f"Failed to initialize: {e}")
            if self._debug:
                print(traceback.format_exc())
            return

        self._ui.append_output(
            "╔════════════════════════════════════════╗\n"
            "║  CLIA - CLI Coding Assistant           ║\n"
            "║  Type /help for available commands     ║\n"
            "╚════════════════════════════════════════╝"
        )

        async def input_loop() -> None:
            """Process user input in a loop."""
            while self._is_running and not shutdown_event.is_set():
                try:
                    user_input = await self._ui.get_input()

                    if user_input is None:
                        break

                    if not user_input.strip():
                        continue

                    if user_input.startswith("/"):
                        should_exit = await self._command_handler.handle(user_input)
                        if should_exit:
                            break
                        continue

                    self._ui.append_output("\n💭 Thinking...")

                    try:
                        response = await self._orchestrator.process_message(user_input)

                        if response.thinking:
                            self._ui.append_output(f"\n💭 {response.thinking}")

                        self._ui.append_output(f"\n{response.content}")

                        if response.tool_calls:
                            self._ui.append_output("\nTools used:")
                            for call in response.tool_calls:
                                self._ui.append_output(f"  • {call.get('name', 'unknown')}")

                        if response.usage:
                            status_bar.add_tokens(
                                prompt_tokens=response.usage.get("prompt_tokens", 0),
                                completion_tokens=response.usage.get("completion_tokens", 0),
                            )

                        if response.metadata.get("model"):
                            status_bar.update(model=response.metadata["model"])

                    except ProviderError as e:
                        self._ui.append_output(f"\n✗ Provider error: {e}")
                        if self._debug:
                            self._ui.append_output(traceback.format_exc())
                    except Exception as e:
                        self._ui.append_output(f"\n✗ Error: {e}")
                        if self._debug:
                            self._ui.append_output(traceback.format_exc())
                        logger.exception("Error processing message")

                except KeyboardInterrupt:
                    self._ui.append_output("\nℹ Use /exit or Ctrl+D to quit.")
                except EOFError:
                    break

            self._ui.exit()

        try:
            ui_task = asyncio.create_task(self._ui.run())
            input_task = asyncio.create_task(input_loop())

            done, pending = await asyncio.wait(
                [ui_task, input_task],
                return_when=asyncio.FIRST_COMPLETED,
            )

            for task in pending:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

        finally:
            self._is_running = False

    async def shutdown(self) -> None:
        """Shutdown the CLI application."""
        self._is_running = False
        if self._ui:
            self._ui.exit()
