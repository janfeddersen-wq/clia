"""
Slash commands handling.

This module handles slash commands like /help, /exit, etc.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from clia.agents.orchestrator import AgentOrchestrator
    from clia.cli.output_handler import OutputHandler
    from clia.cli.ui import TerminalUI
    from clia.config.models import Config
    from clia.persistence.store import ConversationStore

__all__ = ["CommandHandler", "Command"]


class Command:
    """Represents a slash command.

    Attributes:
        name: Command name (without slash).
        description: Command description.
        aliases: Alternative names.
        usage: Usage string.
    """

    def __init__(
        self,
        name: str,
        description: str,
        aliases: list[str] | None = None,
        usage: str | None = None,
    ) -> None:
        """Initialize command.

        Args:
            name: Command name.
            description: Description.
            aliases: Alternative names.
            usage: Usage string.
        """
        self.name = name
        self.description = description
        self.aliases = aliases or []
        self.usage = usage


class CommandHandler:
    """Handles slash commands.

    Example:
        >>> handler = CommandHandler(orchestrator, output, config, store)
        >>> should_exit = await handler.handle("/help")
    """

    COMMANDS = [
        Command("help", "Show available commands", ["h", "?"]),
        Command("exit", "Exit CLIA", ["quit", "q"]),
        Command("clear", "Clear the screen", ["cls"]),
        Command("history", "Show input history", usage="/history [count]"),
        Command("session", "Manage sessions", ["s"], "/session [new <name>|list|switch <name>]"),
        Command("thread", "Start a new thread", ["t"], "/thread [title]"),
        Command("checkpoint", "Manage checkpoints", ["cp"], "/checkpoint [create|list|restore <id>]"),
        Command("yolo", "Toggle YOLO mode (skip approvals)"),
        Command("config", "Show current configuration"),
        Command("tools", "List available tools"),
    ]

    def __init__(
        self,
        orchestrator: AgentOrchestrator,
        output_handler: OutputHandler,
        config: Config | None = None,
        store: ConversationStore | None = None,
        history_file: Path | None = None,
        ui: TerminalUI | None = None,
    ) -> None:
        """Initialize command handler.

        Args:
            orchestrator: Agent orchestrator.
            output_handler: Output handler.
            config: Application config.
            store: Conversation store.
            history_file: Path to history file.
            ui: Terminal UI for output.
        """
        self._orchestrator = orchestrator
        self._output = output_handler
        self._config = config
        self._store = store
        self._history_file = history_file
        self._ui = ui
        self._yolo_mode = False

    def _print(self, message: str) -> None:
        """Print message to UI or output handler.

        Args:
            message: Message to print.
        """
        if self._ui:
            self._ui.append_output(message)
        else:
            self._print(message)

    def _print_info(self, message: str) -> None:
        """Print info message."""
        if self._ui:
            self._ui.append_output(f"ℹ {message}")
        else:
            self._print_info(message)

    def _print_error(self, message: str) -> None:
        """Print error message."""
        if self._ui:
            self._ui.append_output(f"✗ {message}")
        else:
            self._print_error(message)

    def _print_success(self, message: str) -> None:
        """Print success message."""
        if self._ui:
            self._ui.append_output(f"✓ {message}")
        else:
            self._print_success(message)

    def _print_warning(self, message: str) -> None:
        """Print warning message."""
        if self._ui:
            self._ui.append_output(f"⚠ {message}")
        else:
            self._print_warning(message)

    @property
    def yolo_mode(self) -> bool:
        """Get YOLO mode status."""
        return self._yolo_mode

    async def handle(self, command: str) -> bool:
        """Handle a slash command.

        Args:
            command: Command string (including slash).

        Returns:
            True if should exit application.
        """
        parts = command[1:].split()
        if not parts:
            return False

        cmd_name = parts[0].lower()
        args = parts[1:]

        for cmd in self.COMMANDS:
            if cmd_name == cmd.name or cmd_name in cmd.aliases:
                return await self._execute(cmd.name, args)

        self._print_error(f"Unknown command: {cmd_name}")
        self._print_info("Type /help for available commands.")
        return False

    async def _execute(self, name: str, args: list[str]) -> bool:
        """Execute a command.

        Args:
            name: Command name.
            args: Command arguments.

        Returns:
            True if should exit.
        """
        if name == "help":
            self._show_help()
        elif name == "exit":
            return True
        elif name == "clear":
            self._clear_screen()
        elif name == "history":
            self._show_history(args)
        elif name == "session":
            await self._handle_session(args)
        elif name == "thread":
            await self._handle_thread(args)
        elif name == "checkpoint":
            await self._handle_checkpoint(args)
        elif name == "yolo":
            self._toggle_yolo()
        elif name == "config":
            self._show_config()
        elif name == "tools":
            self._list_tools()

        return False

    def _show_help(self) -> None:
        """Show help message."""
        self._print_info("Available commands:\n")
        for cmd in self.COMMANDS:
            aliases = f" ({', '.join(cmd.aliases)})" if cmd.aliases else ""
            self._print(f"  /{cmd.name}{aliases}")
            self._print(f"    {cmd.description}")
            if cmd.usage:
                self._print(f"    Usage: {cmd.usage}")

    def _clear_screen(self) -> None:
        """Clear the terminal screen."""
        if self._ui:
            self._ui.clear_output()
        else:
            print("\033[2J\033[H", end="")

    def _show_history(self, args: list[str]) -> None:
        """Show command history.

        Args:
            args: Optional count argument.
        """
        count = 20
        if args:
            try:
                count = int(args[0])
            except ValueError:
                self._print_error("Invalid count. Usage: /history [count]")
                return

        if self._history_file is None or not self._history_file.exists():
            self._print_info("No history available.")
            return

        try:
            lines = self._history_file.read_text().strip().split("\n")
            recent = lines[-count:] if len(lines) > count else lines

            self._print_info(f"Recent history ({len(recent)} entries):\n")
            for i, line in enumerate(recent, 1):
                self._print(f"  {i:3}. {line}")
        except Exception as e:
            self._print_error(f"Error reading history: {e}")

    async def _handle_session(self, args: list[str]) -> None:
        """Handle session commands."""
        if not args:
            self._print_info(
                f"Current session: {self._orchestrator.current_session_id}"
            )
            return

        action = args[0]

        if action == "new":
            if len(args) < 2:
                self._print_error("Usage: /session new <name>")
                return
            session_id = await self._orchestrator.start_session(args[1])
            self._print_success(f"Started session: {session_id}")

        elif action == "list":
            if self._store is None:
                self._print_error("Store not available.")
                return
            sessions = await self._store.list_sessions()
            if not sessions:
                self._print_info("No sessions found.")
                return
            self._print_info(f"Sessions ({len(sessions)}):\n")
            for s in sessions:
                current = " (current)" if s.id == self._orchestrator.current_session_id else ""
                self._print(f"  • {s.name}{current}")
                self._print(f"    ID: {s.id}")
                if s.description:
                    self._print(f"    {s.description}")

        elif action == "switch":
            if len(args) < 2:
                self._print_error("Usage: /session switch <name>")
                return
            if self._store is None:
                self._print_error("Store not available.")
                return
            session = await self._store.get_session_by_name(args[1])
            if session is None:
                self._print_error(f"Session not found: {args[1]}")
                return
            await self._orchestrator.start_session(session.name)
            self._print_success(f"Switched to session: {session.name}")

        else:
            self._print_error("Usage: /session [new <name>|list|switch <name>]")

    async def _handle_thread(self, args: list[str]) -> None:
        """Handle thread commands."""
        title = " ".join(args) if args else ""
        thread_id = await self._orchestrator.start_thread(title)
        self._print_success(f"Started new thread: {thread_id}")

    async def _handle_checkpoint(self, args: list[str]) -> None:
        """Handle checkpoint commands."""
        if self._store is None:
            self._print_error("Store not available.")
            return

        thread_id = self._orchestrator.current_thread_id
        if thread_id is None:
            self._print_error("No active thread.")
            return

        if not args:
            args = ["list"]

        action = args[0]

        if action == "create":
            description = " ".join(args[1:]) if len(args) > 1 else ""
            messages = await self._store.list_messages(thread_id, limit=1)
            if not messages:
                self._print_error("No messages in thread to checkpoint.")
                return
            checkpoint = await self._store.create_checkpoint(
                thread_id=thread_id,
                message_id=messages[-1].id,
                description=description,
            )
            self._print_success(f"Created checkpoint: {checkpoint.id}")

        elif action == "list":
            checkpoints = await self._store.list_checkpoints(thread_id)
            if not checkpoints:
                self._print_info("No checkpoints in current thread.")
                return
            self._print_info(f"Checkpoints ({len(checkpoints)}):\n")
            for cp in checkpoints:
                desc = f" - {cp.description}" if cp.description else ""
                self._print(f"  • {cp.id[:8]}{desc}")
                self._print(f"    Created: {cp.created_at}")

        elif action == "restore":
            if len(args) < 2:
                self._print_error("Usage: /checkpoint restore <id>")
                return
            checkpoint_id = args[1]
            checkpoints = await self._store.list_checkpoints(thread_id)
            matching = [cp for cp in checkpoints if cp.id.startswith(checkpoint_id)]
            if not matching:
                self._print_error(f"Checkpoint not found: {checkpoint_id}")
                return
            if len(matching) > 1:
                self._print_error("Ambiguous checkpoint ID. Be more specific.")
                return
            success = await self._store.restore_checkpoint(matching[0].id)
            if success:
                self._print_success(f"Restored to checkpoint: {matching[0].id}")
            else:
                self._print_error("Failed to restore checkpoint.")

        else:
            self._print_error("Usage: /checkpoint [create|list|restore <id>]")

    def _toggle_yolo(self) -> None:
        """Toggle YOLO mode."""
        self._yolo_mode = not self._yolo_mode
        status = "enabled" if self._yolo_mode else "disabled"
        if self._yolo_mode:
            self._print_warning(f"YOLO mode {status} - all tool approvals will be skipped!")
        else:
            self._print_success(f"YOLO mode {status} - tool approvals are active.")

    def _show_config(self) -> None:
        """Show current configuration."""
        if self._config is None:
            self._print_error("Configuration not available.")
            return

        self._print_info("Current configuration:\n")

        self._print("  Provider:")
        self._print(f"    Name: {self._config.provider.name}")
        self._print(f"    Model: {self._config.provider.model}")
        self._print(f"    Temperature: {self._config.provider.temperature}")
        self._print(f"    Max tokens: {self._config.provider.max_tokens}")

        self._print("\n  CLI:")
        self._print(f"    Theme: {self._config.cli.theme}")
        self._print(f"    Syntax highlighting: {self._config.cli.syntax_highlighting}")
        self._print(f"    History file: {self._config.cli.history_file}")

        self._print("\n  Approval:")
        self._print(f"    YOLO mode: {self._yolo_mode}")
        self._print(f"    Timeout: {self._config.approval.timeout}s")

        self._print("\n  Persistence:")
        self._print(f"    Database: {self._config.persistence.database_path}")

    def _list_tools(self) -> None:
        """List available tools."""
        tools = self._orchestrator.tool_registry.list_all()
        if not tools:
            self._print_info("No tools registered.")
            return

        self._print_info(f"Available tools ({len(tools)}):\n")
        for tool in tools:
            risk = tool.risk_level.name.lower()
            self._print(f"  • {tool.name} [{risk}]")
            self._print(f"    {tool.metadata.description}")
