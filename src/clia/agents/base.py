"""
Base agent implementation.

This module provides the BaseAgent class that handles LLM interactions
with tool calling support.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, AsyncIterator

if TYPE_CHECKING:
    from clia.config.models import ProviderConfig
    from clia.core.event_bus import EventBus
    from clia.providers.base import BaseProvider
    from clia.tools.registry import ToolRegistry

__all__ = ["BaseAgent", "AgentResponse", "AgentContext"]

logger = logging.getLogger(__name__)


@dataclass
class AgentContext:
    """Context for agent execution.

    Attributes:
        session_id: Current session ID.
        thread_id: Current thread ID.
        message_history: Previous messages in conversation.
        system_prompt: System prompt override.
        temperature: Temperature override.
        max_tokens: Max tokens override.
    """

    session_id: str = ""
    thread_id: str = ""
    message_history: list[dict[str, Any]] = field(default_factory=list)
    system_prompt: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None


@dataclass
class AgentResponse:
    """Response from an agent.

    Attributes:
        content: Response content.
        thinking: Optional thinking content.
        tool_calls: Tool calls made during response.
        usage: Token usage statistics.
        metadata: Additional metadata.
    """

    content: str
    thinking: str | None = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    usage: dict[str, int] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)


class BaseAgent:
    """Agent that handles LLM interactions with tool support.

    Attributes:
        name: Agent name.
        provider_config: Provider configuration.

    Example:
        >>> agent = BaseAgent("main", provider_config, tool_registry)
        >>> response = await agent.run("Hello!", context)
        >>> async for chunk in agent.stream("Hello!", context):
        ...     print(chunk, end="")
    """

    MAX_TOOL_ITERATIONS = 10

    def __init__(
        self,
        name: str,
        provider_config: ProviderConfig,
        tool_registry: ToolRegistry | None = None,
        event_bus: EventBus | None = None,
        system_prompt: str = "",
    ) -> None:
        """Initialize the agent.

        Args:
            name: Agent name.
            provider_config: Provider configuration.
            tool_registry: Tool registry for tool calls.
            event_bus: Event bus for events.
            system_prompt: Default system prompt.
        """
        self._name = name
        self._provider_config = provider_config
        self._tool_registry = tool_registry
        self._event_bus = event_bus
        self._system_prompt = system_prompt
        self._provider: BaseProvider | None = None

    @property
    def name(self) -> str:
        """Get agent name."""
        return self._name

    @property
    def provider_config(self) -> ProviderConfig:
        """Get provider configuration."""
        return self._provider_config

    async def initialize(self) -> None:
        """Initialize the provider."""
        from clia.providers.factory import ProviderFactory

        self._provider = ProviderFactory.create(self._provider_config)
        logger.info(f"Agent {self._name} initialized with provider {self._provider.name}")

    def _build_messages(
        self,
        message: str,
        context: AgentContext,
    ) -> list[Any]:
        """Build message list for the provider.

        Args:
            message: Current user message.
            context: Agent context with history.

        Returns:
            List of Message objects.
        """
        from clia.providers.base import Message

        messages = []
        for msg in context.message_history:
            messages.append(Message(
                role=msg.get("role", "user"),
                content=msg.get("content", ""),
            ))
        messages.append(Message(role="user", content=message))
        return messages

    def _get_tool_schemas(self) -> list[dict[str, Any]] | None:
        """Get tool schemas for the provider.

        Returns:
            List of tool schemas or None if no tools.
        """
        if self._tool_registry is None:
            return None
        schemas = self._tool_registry.get_tool_schemas()
        return schemas if schemas else None

    async def _execute_tool(
        self,
        tool_name: str,
        tool_input: dict[str, Any],
    ) -> str:
        """Execute a tool and return the result.

        Args:
            tool_name: Name of the tool to execute.
            tool_input: Tool input parameters.

        Returns:
            Tool execution result as string.
        """
        if self._tool_registry is None:
            return f"Error: No tool registry available"

        try:
            result = await self._tool_registry.execute(tool_name, tool_input)
            if isinstance(result, dict):
                return json.dumps(result, indent=2)
            return str(result)
        except Exception as e:
            logger.exception(f"Tool execution error: {e}")
            return f"Error executing tool {tool_name}: {e}"

    async def run(
        self,
        message: str,
        context: AgentContext | None = None,
    ) -> AgentResponse:
        """Run the agent with a message.

        Args:
            message: User message.
            context: Execution context.

        Returns:
            AgentResponse with result.
        """
        if self._provider is None:
            await self.initialize()

        context = context or AgentContext()
        messages = self._build_messages(message, context)
        system = context.system_prompt or self._system_prompt
        tool_schemas = self._get_tool_schemas()
        all_tool_calls: list[dict[str, Any]] = []
        total_usage: dict[str, int] = {"prompt_tokens": 0, "completion_tokens": 0}

        for iteration in range(self.MAX_TOOL_ITERATIONS):
            response = await self._provider.complete(
                messages=messages,
                system=system,
                temperature=context.temperature or self._provider_config.temperature,
                max_tokens=context.max_tokens or self._provider_config.max_tokens,
                tools=tool_schemas,
            )

            for key in total_usage:
                total_usage[key] += response.usage.get(key, 0)

            if not response.tool_calls:
                return AgentResponse(
                    content=response.content,
                    thinking=response.thinking,
                    tool_calls=all_tool_calls,
                    usage=total_usage,
                    metadata={"model": response.model, "iterations": iteration + 1},
                )

            from clia.providers.base import Message

            messages.append(Message(role="assistant", content=response.content))

            for tool_call in response.tool_calls:
                tool_name = tool_call.get("name", "")
                tool_input = tool_call.get("input", {})
                tool_id = tool_call.get("id", "")

                logger.info(f"Executing tool: {tool_name}")
                all_tool_calls.append(tool_call)

                result = await self._execute_tool(tool_name, tool_input)

                messages.append(Message(
                    role="user",
                    content=f"Tool result for {tool_name} (id={tool_id}):\n{result}",
                ))

        return AgentResponse(
            content="Max tool iterations reached. Please try again.",
            tool_calls=all_tool_calls,
            usage=total_usage,
            metadata={"error": "max_iterations"},
        )

    async def stream(
        self,
        message: str,
        context: AgentContext | None = None,
    ) -> AsyncIterator[str]:
        """Stream agent response.

        Args:
            message: User message.
            context: Execution context.

        Yields:
            Response chunks.
        """
        if self._provider is None:
            await self.initialize()

        context = context or AgentContext()
        messages = self._build_messages(message, context)
        system = context.system_prompt or self._system_prompt

        async for chunk in self._provider.stream(
            messages=messages,
            system=system,
            temperature=context.temperature or self._provider_config.temperature,
            max_tokens=context.max_tokens or self._provider_config.max_tokens,
        ):
            if chunk.content:
                yield chunk.content

    async def shutdown(self) -> None:
        """Shutdown the agent and cleanup resources."""
        self._provider = None
        logger.info(f"Agent {self._name} shut down")
