"""
CLIA entry point for `python -m clia`.

This module provides the main entry point for running CLIA as a module.
It handles command-line argument parsing and application initialization.

Usage:
    python -m clia
    python -m clia --config path/to/config.yaml
    python -m clia --help
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from argparse import Namespace


def parse_args() -> Namespace:
    """Parse command-line arguments.

    Returns:
        Namespace: Parsed command-line arguments.
    """
    parser = argparse.ArgumentParser(
        prog="clia",
        description="CLIA - An enterprise-grade CLI Coding Assistant",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  clia                          Start interactive session
  clia --config custom.yaml     Use custom configuration
  clia --debug                  Enable debug mode
  clia --version                Show version and exit
        """,
    )

    parser.add_argument(
        "-c",
        "--config",
        type=Path,
        default=None,
        help="Path to configuration file (default: ~/.config/clia/config.yaml)",
    )

    parser.add_argument(
        "-d",
        "--debug",
        action="store_true",
        default=False,
        help="Enable debug mode with verbose logging",
    )

    parser.add_argument(
        "--no-color",
        action="store_true",
        default=False,
        help="Disable colored output",
    )

    parser.add_argument(
        "--yolo",
        action="store_true",
        default=False,
        help="Enable YOLO mode (skip all approval prompts - DANGEROUS!)",
    )

    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version="%(prog)s 0.1.0",
    )

    return parser.parse_args()


async def async_main(args: Namespace) -> int:
    """Async main entry point.

    Args:
        args: Parsed command-line arguments.

    Returns:
        int: Exit code (0 for success, non-zero for failure).
    """
    from clia.app import CliaApp

    app = CliaApp(
        config_path=args.config,
        debug=args.debug,
        no_color=args.no_color,
        yolo_mode=args.yolo,
    )

    try:
        await app.run()
        return 0
    except KeyboardInterrupt:
        return 130
    except Exception as e:
        if args.debug:
            raise
        print(f"Error: {e}", file=sys.stderr)
        return 1


def main() -> None:
    """Main entry point for the CLI.

    This function is called when running `clia` or `python -m clia`.
    It parses arguments and runs the async main function.
    """
    args = parse_args()

    try:
        exit_code = asyncio.run(async_main(args))
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\nInterrupted by user")
        sys.exit(130)


if __name__ == "__main__":
    main()
