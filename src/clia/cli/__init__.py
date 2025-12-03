"""
CLI interface for CLIA.

This module provides the terminal user interface built with prompt-toolkit:

- CliApplication: Main CLI application
- TerminalUI: Full-screen terminal UI with fixed input area
- InputHandler: Input processing
- OutputHandler: Output rendering
- StatusBar: Status bar display
- Completion: Auto-completion system
- Commands: Slash command handling

Example:
    >>> app = CliApplication(config, event_bus, orchestrator)
    >>> await app.run(shutdown_event)
"""

from __future__ import annotations

__all__ = [
    "CliApplication",
    "InputHandler",
    "OutputHandler",
    "StatusBar",
    "TerminalUI",
]


def __getattr__(name: str) -> object:
    """Lazy import of CLI components."""
    if name == "CliApplication":
        from clia.cli.app import CliApplication

        return CliApplication
    if name == "InputHandler":
        from clia.cli.input_handler import InputHandler

        return InputHandler
    if name == "OutputHandler":
        from clia.cli.output_handler import OutputHandler

        return OutputHandler
    if name == "StatusBar":
        from clia.cli.status_bar import StatusBar

        return StatusBar
    if name == "TerminalUI":
        from clia.cli.ui import TerminalUI

        return TerminalUI
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
