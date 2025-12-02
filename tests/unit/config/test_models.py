"""
Tests for clia.config.models module.
"""

from __future__ import annotations

import pytest

from clia.config.models import (
    Config,
    AppConfig,
    ProviderConfig,
    ApprovalConfig,
)


class TestConfig:
    """Tests for Config model."""

    def test_default_config(self) -> None:
        """Test creating config with defaults."""
        config = Config()
        assert config.app.name == "clia"
        assert config.provider.name == "anthropic"

    def test_config_from_dict(self) -> None:
        """Test creating config from dictionary."""
        data = {
            "app": {"debug": True},
            "provider": {"model": "gpt-4"},
        }
        config = Config.from_dict(data)
        assert config.app.debug is True
        assert config.provider.model == "gpt-4"

    def test_config_merge(self) -> None:
        """Test merging configs."""
        base = Config()
        override = Config(
            app=AppConfig(debug=True),
        )
        merged = base.merge(override)
        assert merged.app.debug is True
        assert merged.provider.name == "anthropic"  # From base


class TestProviderConfig:
    """Tests for ProviderConfig."""

    def test_temperature_validation(self) -> None:
        """Test temperature range validation."""
        # Valid
        config = ProviderConfig(temperature=0.5)
        assert config.temperature == 0.5

        # Invalid - should raise
        with pytest.raises(ValueError):
            ProviderConfig(temperature=3.0)

    def test_max_tokens_validation(self) -> None:
        """Test max_tokens validation."""
        with pytest.raises(ValueError):
            ProviderConfig(max_tokens=0)


class TestApprovalConfig:
    """Tests for ApprovalConfig."""

    def test_default_dangerous_operations(self) -> None:
        """Test default dangerous operations list."""
        config = ApprovalConfig()
        assert "shell_execute" in config.dangerous_operations
        assert "file_delete" in config.dangerous_operations

    def test_yolo_mode_default(self) -> None:
        """Test YOLO mode is disabled by default."""
        config = ApprovalConfig()
        assert config.yolo_mode is False
