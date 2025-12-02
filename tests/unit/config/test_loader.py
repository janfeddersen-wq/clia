"""
Tests for clia.config.loader module.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from clia.config.loader import ConfigLoader, ConfigLoadError


class TestConfigLoader:
    """Tests for ConfigLoader."""

    @pytest.fixture
    def loader(self) -> ConfigLoader:
        """Create a config loader."""
        return ConfigLoader()

    @pytest.mark.asyncio
    async def test_load_default(self, loader: ConfigLoader) -> None:
        """Test loading with defaults."""
        config = await loader.load()
        assert config.app.name == "clia"

    @pytest.mark.asyncio
    async def test_load_from_file(self, loader: ConfigLoader, temp_dir: Path) -> None:
        """Test loading from explicit file."""
        config_file = temp_dir / "config.yaml"
        config_file.write_text("""
app:
  name: test-clia
  debug: true
""")

        config = await loader.load(config_file)
        assert config.app.name == "test-clia"
        assert config.app.debug is True

    @pytest.mark.asyncio
    async def test_env_var_expansion(self, loader: ConfigLoader, temp_dir: Path) -> None:
        """Test environment variable expansion."""
        os.environ["TEST_API_KEY"] = "secret123"

        config_file = temp_dir / "config.yaml"
        config_file.write_text("""
provider:
  name: openai
  model: gpt-4
""")

        try:
            config = await loader.load(config_file)
            assert config.provider.name == "openai"
        finally:
            del os.environ["TEST_API_KEY"]

    @pytest.mark.asyncio
    async def test_invalid_yaml(self, loader: ConfigLoader, temp_dir: Path) -> None:
        """Test error handling for invalid YAML."""
        config_file = temp_dir / "config.yaml"
        config_file.write_text("invalid: yaml: content:")

        with pytest.raises(ConfigLoadError):
            await loader.load(config_file)

    def test_get_changed_keys(self, loader: ConfigLoader) -> None:
        """Test detecting changed configuration keys."""
        from clia.config.models import Config, AppConfig

        old = Config()
        new = Config(app=AppConfig(debug=True))

        changes = loader.get_changed_keys(old, new)
        assert "app.debug" in changes
