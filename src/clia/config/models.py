"""
Pydantic configuration models.

This module defines the configuration schema using Pydantic models.
All configuration is validated and typed, with sensible defaults.

The configuration hierarchy:
    Config
    ├── AppConfig
    ├── ProviderConfig
    ├── RateLimitConfig
    ├── ApprovalConfig
    ├── ThinkingConfig
    ├── PersistenceConfig
    ├── CliConfig
    ├── ToolsConfig
    ├── AgentsConfig
    └── LoggingConfig
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, SecretStr

__all__ = [
    "Config",
    "AppConfig",
    "ProviderConfig",
    "RateLimitConfig",
    "ApprovalConfig",
    "ThinkingConfig",
    "PersistenceConfig",
    "CliConfig",
    "ToolsConfig",
    "ShellConfig",
    "BuiltinToolsConfig",
    "AgentsConfig",
    "DefaultAgentConfig",
    "PipelinesConfig",
    "LoggingConfig",
]


class AppConfig(BaseModel):
    """Application-level configuration.

    Attributes:
        name: Application name.
        version: Application version.
        debug: Enable debug mode.
        log_level: Logging level.
    """

    name: str = "clia"
    version: str = "0.1.0"
    debug: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"


class ProviderConfig(BaseModel):
    """LLM provider configuration.

    Attributes:
        name: Provider name (anthropic, openai, ollama, google).
        model: Model identifier.
        api_key: API key (supports ${ENV_VAR} syntax).
        base_url: Optional base URL override.
        timeout: Request timeout in seconds.
        max_retries: Maximum retry attempts.
        temperature: Sampling temperature.
        max_tokens: Maximum response tokens.
    """

    name: Literal["anthropic", "openai", "ollama", "google"] = "anthropic"
    model: str = "claude-3-5-sonnet-20241022"
    api_key: SecretStr | None = None
    base_url: str | None = None
    timeout: int = 120
    max_retries: int = 3
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=4096, ge=1)


class RateLimitConfig(BaseModel):
    """Rate limiting configuration.

    Attributes:
        requests_per_minute: Maximum requests per minute.
        tokens_per_minute: Maximum tokens per minute.
        enabled: Whether rate limiting is enabled.
    """

    requests_per_minute: int = Field(default=60, ge=1)
    tokens_per_minute: int = Field(default=100000, ge=1)
    enabled: bool = True


class ApprovalConfig(BaseModel):
    """Approval workflow configuration.

    Attributes:
        yolo_mode: Skip all approvals (dangerous!).
        dangerous_operations: Operations that always require approval.
        auto_approve_patterns: Regex patterns for auto-approval.
        timeout: Approval prompt timeout in seconds.
    """

    yolo_mode: bool = False
    dangerous_operations: list[str] = Field(
        default_factory=lambda: [
            "shell_execute",
            "file_write",
            "file_delete",
            "git_push",
            "npm_publish",
        ]
    )
    auto_approve_patterns: list[str] = Field(
        default_factory=lambda: [
            r"read_file:.*\.py$",
            r"search:.*",
        ]
    )
    timeout: int = Field(default=60, ge=1)


class ThinkingConfig(BaseModel):
    """Extended thinking configuration.

    Attributes:
        enabled: Enable thinking extraction.
        display: Display mode (hidden, collapsed, expanded).
        persist: Store thinking in database.
    """

    enabled: bool = True
    display: Literal["hidden", "collapsed", "expanded"] = "collapsed"
    persist: bool = True


class PersistenceConfig(BaseModel):
    """Persistence layer configuration.

    Attributes:
        database_path: Path to SQLite database.
        wal_mode: Enable WAL mode for better concurrency.
        pool_size: Connection pool size.
        checkpoint_interval: Checkpoint interval in messages.
    """

    database_path: Path = Path("~/.clia/data/clia.db")
    wal_mode: bool = True
    pool_size: int = Field(default=5, ge=1)
    checkpoint_interval: int = Field(default=10, ge=1)

    def get_expanded_path(self) -> Path:
        """Get the expanded database path.

        Returns:
            Expanded path with ~ resolved.
        """
        return self.database_path.expanduser()


class CliConfig(BaseModel):
    """CLI interface configuration.

    Attributes:
        theme: Color scheme (dark, light, auto).
        syntax_highlighting: Enable syntax highlighting.
        max_output_lines: Maximum output lines before truncation.
        history_file: Path to history file.
        max_history: Maximum history entries.
        multiline: Enable multiline input mode.
    """

    theme: Literal["dark", "light", "auto"] = "dark"
    syntax_highlighting: bool = True
    max_output_lines: int = Field(default=500, ge=1)
    history_file: Path = Path("~/.clia/history")
    max_history: int = Field(default=10000, ge=1)
    multiline: bool = True


class ShellConfig(BaseModel):
    """Shell execution configuration.

    Attributes:
        shell: Default shell to use.
        timeout: Default command timeout in seconds.
        cwd: Working directory (None for current).
        env: Additional environment variables.
    """

    shell: str = "/bin/bash"
    timeout: int = Field(default=30, ge=1)
    cwd: Path | None = None
    env: dict[str, str] = Field(default_factory=dict)


class BuiltinToolsConfig(BaseModel):
    """Built-in tools configuration.

    Attributes:
        file_ops: Enable file operations.
        shell: Enable shell execution.
        search: Enable code search.
    """

    file_ops: bool = True
    shell: bool = True
    search: bool = True


class ToolsConfig(BaseModel):
    """Tool system configuration.

    Attributes:
        builtin: Built-in tools configuration.
        plugin_dirs: Directories to search for plugins.
        shell: Shell execution configuration.
    """

    builtin: BuiltinToolsConfig = Field(default_factory=BuiltinToolsConfig)
    plugin_dirs: list[Path] = Field(
        default_factory=lambda: [
            Path("~/.clia/plugins"),
            Path("./plugins"),
        ]
    )
    shell: ShellConfig = Field(default_factory=ShellConfig)


class DefaultAgentConfig(BaseModel):
    """Default agent configuration.

    Attributes:
        system_prompt: Default system prompt.
        max_turns: Maximum conversation turns before summarization.
        summarization: Enable conversation summarization.
    """

    system_prompt: str = Field(
        default="""
You are CLIA, a helpful coding assistant.
You help users with coding tasks by reading, writing, and modifying files.
Always explain your reasoning and ask for clarification when needed.
""".strip()
    )
    max_turns: int = Field(default=50, ge=1)
    summarization: bool = True


class PipelinesConfig(BaseModel):
    """Pipeline-specific configuration.

    Attributes:
        coding_enabled: Enable coding pipeline.
        coding_review_iterations: Number of review iterations.
        review_enabled: Enable review pipeline.
        review_auto_fix: Automatically apply fixes.
    """

    coding_enabled: bool = True
    coding_review_iterations: int = Field(default=2, ge=0)
    review_enabled: bool = True
    review_auto_fix: bool = False


class AgentsConfig(BaseModel):
    """Agent system configuration.

    Attributes:
        default: Default agent configuration.
        pipelines: Pipeline configurations.
    """

    default: DefaultAgentConfig = Field(default_factory=DefaultAgentConfig)
    pipelines: PipelinesConfig = Field(default_factory=PipelinesConfig)


class LoggingConfig(BaseModel):
    """Logging configuration.

    Attributes:
        file: Log file path.
        format: Log format string.
        rotate: Enable log rotation.
        max_size_mb: Maximum log file size in MB.
        backup_count: Number of backup files to keep.
    """

    file: Path = Path("~/.clia/logs/clia.log")
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    rotate: bool = True
    max_size_mb: int = Field(default=10, ge=1)
    backup_count: int = Field(default=5, ge=0)


class Config(BaseModel):
    """Root configuration model.

    This is the top-level configuration containing all subsystem configs.

    Attributes:
        app: Application configuration.
        provider: Primary LLM provider configuration.
        fallback_providers: Fallback provider configurations.
        rate_limit: Rate limiting configuration.
        approval: Approval workflow configuration.
        thinking: Extended thinking configuration.
        persistence: Persistence layer configuration.
        cli: CLI interface configuration.
        tools: Tool system configuration.
        agents: Agent system configuration.
        logging: Logging configuration.
    """

    app: AppConfig = Field(default_factory=AppConfig)
    provider: ProviderConfig = Field(default_factory=ProviderConfig)
    fallback_providers: list[ProviderConfig] = Field(default_factory=list)
    rate_limit: RateLimitConfig = Field(default_factory=RateLimitConfig)
    approval: ApprovalConfig = Field(default_factory=ApprovalConfig)
    thinking: ThinkingConfig = Field(default_factory=ThinkingConfig)
    persistence: PersistenceConfig = Field(default_factory=PersistenceConfig)
    cli: CliConfig = Field(default_factory=CliConfig)
    tools: ToolsConfig = Field(default_factory=ToolsConfig)
    agents: AgentsConfig = Field(default_factory=AgentsConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)

    model_config = {"extra": "forbid"}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Config:
        """Create config from dictionary.

        Args:
            data: Configuration dictionary.

        Returns:
            Config instance.
        """
        return cls.model_validate(data)

    def merge(self, other: Config) -> Config:
        """Merge another config into this one.

        Values from `other` override values in `self`.

        Args:
            other: Config to merge.

        Returns:
            Merged config.
        """
        self_dict = self.model_dump()
        other_dict = other.model_dump(exclude_unset=True)
        merged = self._deep_merge(self_dict, other_dict)
        return Config.model_validate(merged)

    def _deep_merge(
        self,
        base: dict[str, Any],
        override: dict[str, Any],
    ) -> dict[str, Any]:
        """Deep merge two dictionaries.

        Args:
            base: Base dictionary.
            override: Override dictionary.

        Returns:
            Merged dictionary.
        """
        result = base.copy()
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        return result
