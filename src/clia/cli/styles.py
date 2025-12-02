"""
Pygments styles for syntax highlighting.

This module provides custom styles for the CLI.
"""

from __future__ import annotations

__all__ = ["get_style", "CLIA_DARK_STYLE", "CLIA_LIGHT_STYLE"]


# Dark theme colors
CLIA_DARK_STYLE = {
    "prompt": "ansicyan bold",
    "output": "ansigreen",
    "thinking": "ansigray",
    "error": "ansired bold",
    "warning": "ansiyellow",
    "info": "ansiblue",
    "code": "ansiwhite",
    "tool": "ansimagenta",
}

# Light theme colors
CLIA_LIGHT_STYLE = {
    "prompt": "ansiblue bold",
    "output": "ansigreen",
    "thinking": "ansigray",
    "error": "ansired bold",
    "warning": "ansiyellow",
    "info": "ansiblue",
    "code": "ansiblack",
    "tool": "ansimagenta",
}


def get_style(theme: str = "dark") -> dict[str, str]:
    """Get style for the specified theme.

    Args:
        theme: Theme name (dark, light, auto).

    Returns:
        Style dictionary.
    """
    if theme == "light":
        return CLIA_LIGHT_STYLE
    elif theme == "auto":
        # Try to detect terminal theme
        # For now, default to dark
        return CLIA_DARK_STYLE
    else:
        return CLIA_DARK_STYLE


def create_prompt_style(theme: str = "dark") -> object:
    """Create a prompt-toolkit style.

    Args:
        theme: Theme name.

    Returns:
        Style object.
    """
    from prompt_toolkit.styles import Style

    style_dict = get_style(theme)

    return Style.from_dict({
        "prompt": style_dict["prompt"],
        "output": style_dict["output"],
        "": "",  # Default
    })
