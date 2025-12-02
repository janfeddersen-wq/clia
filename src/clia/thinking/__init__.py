"""
Extended thinking support.

This module provides support for extracting and displaying
extended thinking from model responses:

- ThinkingContent: Models for thinking data
- ThinkingExtractor: Extract thinking from responses
- ThinkingFormatter: Format thinking for display/storage

Example:
    >>> extractor = ThinkingExtractor()
    >>> thinking = extractor.extract(response)
    >>> formatted = ThinkingFormatter.format(thinking, mode="collapsed")
"""

from __future__ import annotations

__all__ = [
    "ThinkingContent",
    "ThinkingExtractor",
    "ThinkingFormatter",
]


def __getattr__(name: str) -> object:
    """Lazy import of thinking components."""
    if name == "ThinkingContent":
        from clia.thinking.models import ThinkingContent

        return ThinkingContent
    if name == "ThinkingExtractor":
        from clia.thinking.extractor import ThinkingExtractor

        return ThinkingExtractor
    if name == "ThinkingFormatter":
        from clia.thinking.formatter import ThinkingFormatter

        return ThinkingFormatter
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
