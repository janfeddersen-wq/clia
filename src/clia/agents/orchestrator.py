"""
Multi-agent orchestration.

This module provides the AgentOrchestrator which coordinates
multiple agents and manages conversation flow.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any, AsyncIterator

from clia.tools.registry import ToolRegistry

if TYPE_CHECKING:
    from clia.agents.base import AgentContext, AgentResponse, BaseAgent
    from clia.config.models import Config
    from clia.core.event_bus import EventBus
    from clia.persistence.store import ConversationStore

__all__ = ["AgentOrchestrator"]

logger = logging.getLogger(__name__)


class AgentOrchestrator:
    """Coordinates multiple agents for complex tasks.

    The orchestrator manages agent lifecycle, routes messages,
    handles tool execution, and maintains conversation context.

    Attributes:
        current_session_id: Current session ID.
        current_thread_id: Current thread ID.

    Example:
        >>> orchestrator = AgentOrchestrator(config, event_bus, tools, store)
        >>> response = await orchestrator.process_message("Help me write a function")
    """

    def __init__(
        self,
        config: Config,
        event_bus: EventBus,
        tool_registry: ToolRegistry,
        store: ConversationStore,
    ) -> None:
        """Initialize the orchestrator.

        Args:
            config: Application configuration.
            event_bus: Event bus.
            tool_registry: Tool registry.
            store: Conversation store.
        """
        self._config = config
        self._event_bus = event_bus
        self._tool_registry = tool_registry
        self._store = store

        self._agents: dict[str, BaseAgent] = {}
        self._current_session_id: str | None = None
        self._current_thread_id: str | None = None
        self._is_running = False

    @property
    def current_session_id(self) -> str | None:
        """Get current session ID."""
        return self._current_session_id

    @property
    def current_thread_id(self) -> str | None:
        """Get current thread ID."""
        return self._current_thread_id

    @property
    def tool_registry(self) -> ToolRegistry:
        """Get tool registry."""
        return self._tool_registry

    async def initialize(self) -> None:
        """Initialize the orchestrator and create agents."""
        from clia.agents.factory import AgentFactory

        factory = AgentFactory(
            self._config,
            self._tool_registry,
            self._event_bus,
        )

        # Create main agent
        self._agents["main"] = factory.create_main_agent()
        await self._agents["main"].initialize()

        # Create other agents as needed
        if self._config.agents.pipelines.coding_enabled:
            self._agents["coding"] = factory.create_coding_agent()
            self._agents["review"] = factory.create_review_agent()
            self._agents["test"] = factory.create_test_agent()

        self._is_running = True
        logger.info(f"Orchestrator initialized with {len(self._agents)} agents")

    async def shutdown(self) -> None:
        """Shutdown all agents."""
        self._is_running = False

        for name, agent in self._agents.items():
            try:
                await agent.shutdown()
            except Exception as e:
                logger.exception(f"Error shutting down agent {name}: {e}")

        self._agents.clear()
        logger.info("Orchestrator shut down")

    async def start_session(self, name: str) -> str:
        """Start or resume a session.

        Args:
            name: Session name.

        Returns:
            Session ID.
        """
        session = await self._store.get_session_by_name(name)

        if session is None:
            session = await self._store.create_session(name)
            # Create initial thread
            thread = await self._store.create_thread(session.id)
            self._current_thread_id = thread.id
        else:
            # Get most recent thread
            threads = await self._store.list_threads(session.id)
            if threads:
                self._current_thread_id = threads[0].id
            else:
                thread = await self._store.create_thread(session.id)
                self._current_thread_id = thread.id

        self._current_session_id = session.id
        logger.info(f"Started session: {name} ({session.id})")
        return session.id

    async def start_thread(self, title: str = "") -> str:
        """Start a new thread in the current session.

        Args:
            title: Optional thread title.

        Returns:
            Thread ID.
        """
        if self._current_session_id is None:
            raise RuntimeError("No session active")

        thread = await self._store.create_thread(
            self._current_session_id,
            title=title,
        )
        self._current_thread_id = thread.id
        logger.info(f"Started thread: {thread.id}")
        return thread.id

    async def process_message(self, message: str) -> AgentResponse:
        """Process a user message.

        Args:
            message: User message.

        Returns:
            Agent response.
        """
        from clia.agents.base import AgentContext

        if self._current_thread_id is None:
            raise RuntimeError("No thread active")

        # Store user message
        await self._store.add_message(
            self._current_thread_id,
            message,
            role="user",
        )

        # Build context with message history
        messages = await self._store.list_messages(self._current_thread_id)
        history = [
            {"role": msg.role.name.lower(), "content": msg.content}
            for msg in messages[:-1]  # Exclude the message we just added
        ]

        context = AgentContext(
            session_id=self._current_session_id or "",
            thread_id=self._current_thread_id,
            message_history=history,
        )

        # Process with main agent
        agent = self._agents.get("main")
        if agent is None:
            raise RuntimeError("Main agent not initialized")

        response = await agent.run(message, context)

        # Store response
        await self._store.add_message(
            self._current_thread_id,
            response.content,
            role="assistant",
            thinking=response.thinking,
        )

        return response

    async def stream_message(self, message: str) -> AsyncIterator[str]:
        """Stream response to a user message.

        Args:
            message: User message.

        Yields:
            Response chunks.
        """
        from clia.agents.base import AgentContext

        if self._current_thread_id is None:
            raise RuntimeError("No thread active")

        # Store user message
        await self._store.add_message(
            self._current_thread_id,
            message,
            role="user",
        )

        # Build context
        context = AgentContext(
            session_id=self._current_session_id or "",
            thread_id=self._current_thread_id,
        )

        # Stream from main agent
        agent = self._agents.get("main")
        if agent is None:
            raise RuntimeError("Main agent not initialized")

        full_response = ""
        async for chunk in agent.stream(message, context):
            full_response += chunk
            yield chunk

        # Store complete response
        await self._store.add_message(
            self._current_thread_id,
            full_response,
            role="assistant",
        )

    def get_agent(self, name: str) -> BaseAgent | None:
        """Get an agent by name.

        Args:
            name: Agent name.

        Returns:
            Agent or None if not found.
        """
        return self._agents.get(name)

    def list_agents(self) -> list[str]:
        """List available agent names.

        Returns:
            List of agent names.
        """
        return list(self._agents.keys())
