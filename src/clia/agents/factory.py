"""
Agent factory.

This module provides the AgentFactory class for creating agents
from configuration.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from clia.agents.base import BaseAgent
    from clia.config.models import Config
    from clia.core.event_bus import EventBus
    from clia.tools.registry import ToolRegistry

__all__ = ["AgentFactory"]

logger = logging.getLogger(__name__)


class AgentFactory:
    """Factory for creating agents from configuration.

    Creates appropriately configured agents based on the
    application configuration.

    Example:
        >>> factory = AgentFactory(config, tool_registry, event_bus)
        >>> agent = factory.create_main_agent()
        >>> code_agent = factory.create_coding_agent()
    """

    def __init__(
        self,
        config: Config,
        tool_registry: ToolRegistry,
        event_bus: EventBus | None = None,
    ) -> None:
        """Initialize the factory.

        Args:
            config: Application configuration.
            tool_registry: Tool registry.
            event_bus: Event bus.
        """
        self._config = config
        self._tool_registry = tool_registry
        self._event_bus = event_bus

    def create_main_agent(self) -> BaseAgent:
        """Create the main conversation agent.

        Returns:
            Configured main agent.
        """
        from clia.agents.base import BaseAgent

        return BaseAgent(
            name="main",
            provider_config=self._config.provider,
            tool_registry=self._tool_registry,
            event_bus=self._event_bus,
            system_prompt=self._config.agents.default.system_prompt,
        )

    def create_coding_agent(self) -> BaseAgent:
        """Create a coding-focused agent.

        Returns:
            Configured coding agent.
        """
        from clia.agents.base import BaseAgent

        system_prompt = """
You are a skilled software developer. Your task is to write clean,
well-documented, and tested code. Follow best practices for the
language and framework being used.

When writing code:
1. Follow DRY, YAGNI, and SOLID principles
2. Write clear docstrings and comments
3. Use type hints where applicable
4. Handle errors appropriately
5. Consider edge cases
"""

        return BaseAgent(
            name="coding",
            provider_config=self._config.provider,
            tool_registry=self._tool_registry,
            event_bus=self._event_bus,
            system_prompt=system_prompt,
        )

    def create_review_agent(self) -> BaseAgent:
        """Create a code review agent.

        Returns:
            Configured review agent.
        """
        from clia.agents.base import BaseAgent

        system_prompt = """
You are an experienced code reviewer. Your task is to review code
for quality, correctness, and best practices.

When reviewing code:
1. Check for bugs and logic errors
2. Verify error handling
3. Ensure code follows best practices
4. Look for security issues
5. Suggest improvements
6. Provide constructive feedback
"""

        return BaseAgent(
            name="review",
            provider_config=self._config.provider,
            tool_registry=self._tool_registry,
            event_bus=self._event_bus,
            system_prompt=system_prompt,
        )

    def create_test_agent(self) -> BaseAgent:
        """Create a test writing agent.

        Returns:
            Configured test agent.
        """
        from clia.agents.base import BaseAgent

        system_prompt = """
You are a test engineer. Your task is to write comprehensive tests
for code.

When writing tests:
1. Cover happy paths and edge cases
2. Test error conditions
3. Use appropriate mocking
4. Write clear test names
5. Follow testing best practices
6. Aim for high coverage
"""

        return BaseAgent(
            name="test",
            provider_config=self._config.provider,
            tool_registry=self._tool_registry,
            event_bus=self._event_bus,
            system_prompt=system_prompt,
        )

    def create_custom_agent(
        self,
        name: str,
        system_prompt: str,
    ) -> BaseAgent:
        """Create a custom agent with a specific system prompt.

        Args:
            name: Agent name.
            system_prompt: System prompt.

        Returns:
            Configured custom agent.
        """
        from clia.agents.base import BaseAgent

        return BaseAgent(
            name=name,
            provider_config=self._config.provider,
            tool_registry=self._tool_registry,
            event_bus=self._event_bus,
            system_prompt=system_prompt,
        )
