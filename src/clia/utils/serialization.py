"""
JSON/message serialization utilities.

This module provides utilities for serializing and deserializing data.
"""

from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any

__all__ = [
    "serialize_message",
    "deserialize_message",
    "json_dumps",
    "json_loads",
    "CliaJsonEncoder",
]


class CliaJsonEncoder(json.JSONEncoder):
    """Custom JSON encoder for CLIA types."""

    def default(self, obj: Any) -> Any:
        """Encode object to JSON-serializable type."""
        if isinstance(obj, datetime):
            return obj.isoformat()
        if isinstance(obj, Path):
            return str(obj)
        if isinstance(obj, Enum):
            return obj.value
        if is_dataclass(obj) and not isinstance(obj, type):
            return asdict(obj)
        if hasattr(obj, "to_dict"):
            return obj.to_dict()
        if hasattr(obj, "__dict__"):
            return obj.__dict__
        return super().default(obj)


def json_dumps(obj: Any, **kwargs: Any) -> str:
    """Serialize object to JSON string.

    Args:
        obj: Object to serialize.
        **kwargs: Additional json.dumps arguments.

    Returns:
        JSON string.
    """
    return json.dumps(obj, cls=CliaJsonEncoder, **kwargs)


def json_loads(s: str, **kwargs: Any) -> Any:
    """Deserialize JSON string to object.

    Args:
        s: JSON string.
        **kwargs: Additional json.loads arguments.

    Returns:
        Deserialized object.
    """
    return json.loads(s, **kwargs)


def serialize_message(message: Any) -> dict[str, Any]:
    """Serialize a message for storage or transmission.

    Args:
        message: Message to serialize.

    Returns:
        Serialized message dictionary.
    """
    if isinstance(message, dict):
        return {
            k: serialize_value(v)
            for k, v in message.items()
        }

    if is_dataclass(message) and not isinstance(message, type):
        return serialize_message(asdict(message))

    if hasattr(message, "to_dict"):
        return serialize_message(message.to_dict())

    return {"value": serialize_value(message)}


def serialize_value(value: Any) -> Any:
    """Serialize a single value.

    Args:
        value: Value to serialize.

    Returns:
        Serialized value.
    """
    if value is None:
        return None
    if isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (list, tuple)):
        return [serialize_value(item) for item in value]
    if isinstance(value, dict):
        return {k: serialize_value(v) for k, v in value.items()}
    if is_dataclass(value) and not isinstance(value, type):
        return serialize_value(asdict(value))
    if hasattr(value, "to_dict"):
        return serialize_value(value.to_dict())

    return str(value)


def deserialize_message(data: dict[str, Any]) -> dict[str, Any]:
    """Deserialize a message from storage.

    Args:
        data: Serialized message data.

    Returns:
        Deserialized message dictionary.
    """
    return {
        k: deserialize_value(v)
        for k, v in data.items()
    }


def deserialize_value(value: Any) -> Any:
    """Deserialize a single value.

    Args:
        value: Value to deserialize.

    Returns:
        Deserialized value.
    """
    if value is None:
        return None
    if isinstance(value, (str, int, float, bool)):
        # Try to parse ISO datetime strings
        if isinstance(value, str):
            try:
                return datetime.fromisoformat(value)
            except ValueError:
                pass
        return value
    if isinstance(value, list):
        return [deserialize_value(item) for item in value]
    if isinstance(value, dict):
        return {k: deserialize_value(v) for k, v in value.items()}

    return value
