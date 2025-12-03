"""
Output rendering with highlighting.

This module handles output display with syntax highlighting.
"""

from __future__ import annotations

import shutil
import sys
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from clia.agents.base import AgentResponse
    from clia.config.models import CliConfig

__all__ = ["OutputHandler"]


class OutputHandler:
    """Handles output rendering.

    Provides formatted output with syntax highlighting.

    Example:
        >>> handler = OutputHandler(config)
        >>> handler.print_response(response)
    """

    # ANSI color codes
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    RED = "\033[31m"

    def __init__(self, config: CliConfig, no_color: bool = False) -> None:
        """Initialize the output handler.

        Args:
            config: CLI configuration.
            no_color: Disable colors.
        """
        self._config = config
        self._no_color = no_color

    def _color(self, code: str) -> str:
        """Get color code if colors enabled."""
        return "" if self._no_color else code

    def print(self, text: str, end: str = "\n") -> None:
        """Print text to stdout.

        Args:
            text: Text to print.
            end: Line ending.
        """
        print(text, end=end, flush=True)

    def print_welcome(self) -> None:
        """Print welcome message."""
        banner = f"""
{self._color(self.CYAN)}{self._color(self.BOLD)}
╔════════════════════════════════════════╗
║  CLIA - CLI Coding Assistant       ║
║  Type /help for available commands ║
╚════════════════════════════════════════╝
{self._color(self.RESET)}"""
        self.print(banner)

    def print_goodbye(self) -> None:
        """Print goodbye message."""
        self.print(f"\n{self._color(self.DIM)}Goodbye! 👋{self._color(self.RESET)}")

    def print_response(self, response: AgentResponse) -> None:
        """Print an agent response.

        Args:
            response: Agent response.
        """
        # Print thinking if present
        if response.thinking:
            self.print_thinking_content(response.thinking)

        # Print response
        self.print(f"\n{self._color(self.GREEN)}{response.content}{self._color(self.RESET)}")

    def print_thinking(self) -> None:
        """Print thinking indicator."""
        self.print(
            f"{self._color(self.DIM)}💭 Thinking...{self._color(self.RESET)}",
            end="",
        )

    def print_thinking_content(self, thinking: str) -> None:
        """Print thinking content.

        Args:
            thinking: Thinking text.
        """
        if self._config.theme != "hidden":
            self.print(
                f"\n{self._color(self.DIM)}💭 Thinking:\n{thinking}{self._color(self.RESET)}"
            )

    def print_chunk(self, chunk: str) -> None:
        """Print a streaming chunk.

        Args:
            chunk: Text chunk.
        """
        sys.stdout.write(chunk)
        sys.stdout.flush()

    def print_newline(self) -> None:
        """Print a newline."""
        self.print("")

    def print_divider(self, width: int | None = None) -> None:
        """Print a horizontal divider line.

        Args:
            width: Width of divider. Defaults to terminal width.
        """
        if width is None:
            width = shutil.get_terminal_size().columns
        divider = "\u2500" * width
        self.print(f"{self._color(self.DIM)}{divider}{self._color(self.RESET)}")

    def print_info(self, message: str) -> None:
        """Print info message.

        Args:
            message: Info message.
        """
        self.print(f"{self._color(self.BLUE)}ℹ {message}{self._color(self.RESET)}")

    def print_warning(self, message: str) -> None:
        """Print warning message.

        Args:
            message: Warning message.
        """
        self.print(f"{self._color(self.YELLOW)}⚠ {message}{self._color(self.RESET)}")

    def print_error(self, message: str) -> None:
        """Print error message.

        Args:
            message: Error message.
        """
        self.print(f"{self._color(self.RED)}✗ {message}{self._color(self.RESET)}")

    def print_success(self, message: str) -> None:
        """Print success message.

        Args:
            message: Success message.
        """
        self.print(f"{self._color(self.GREEN)}✓ {message}{self._color(self.RESET)}")

    def print_code(self, code: str, language: str = "") -> None:
        """Print code with syntax highlighting.

        Args:
            code: Code to print.
            language: Language for highlighting.
        """
        if self._config.syntax_highlighting and not self._no_color:
            try:
                from pygments import highlight
                from pygments.formatters import TerminalFormatter
                from pygments.lexers import get_lexer_by_name, guess_lexer

                if language:
                    lexer = get_lexer_by_name(language)
                else:
                    lexer = guess_lexer(code)

                formatted = highlight(code, lexer, TerminalFormatter())
                self.print(formatted)
                return
            except Exception:
                pass

        # Fallback to plain code
        self.print(code)

    def print_tool_calls(self, tool_calls: list[dict]) -> None:
        """Print tool calls made during response.

        Args:
            tool_calls: List of tool call dicts.
        """
        if not tool_calls:
            return

        self.print(f"\n{self._color(self.DIM)}Tools used:{self._color(self.RESET)}")
        for call in tool_calls:
            name = call.get("name", "unknown")
            self.print(f"  {self._color(self.CYAN)}• {name}{self._color(self.RESET)}")
