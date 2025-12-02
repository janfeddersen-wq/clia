"""
Base pipeline class.

This module provides the abstract base class for all pipelines.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from clia.agents.orchestrator import AgentOrchestrator
    from clia.core.event_bus import EventBus

__all__ = ["BasePipeline", "PipelineResult", "PipelineStep"]

logger = logging.getLogger(__name__)


@dataclass
class PipelineStep:
    """A step in a pipeline.

    Attributes:
        name: Step name.
        agent: Agent to use.
        prompt_template: Prompt template for the step.
        required: Whether step is required.
        on_failure: Action on failure ("abort", "skip", "retry").
    """

    name: str
    agent: str
    prompt_template: str = ""
    required: bool = True
    on_failure: str = "abort"  # abort, skip, retry


@dataclass
class PipelineResult:
    """Result of a pipeline execution.

    Attributes:
        success: Whether pipeline completed successfully.
        outputs: Output from each step.
        errors: Errors from failed steps.
        metadata: Additional metadata.
    """

    success: bool
    outputs: dict[str, Any] = field(default_factory=dict)
    errors: dict[str, str] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)


class BasePipeline(ABC):
    """Abstract base class for pipelines.

    Pipelines coordinate multiple agents to accomplish complex tasks
    in a structured workflow.

    Attributes:
        name: Pipeline name.
        steps: List of pipeline steps.

    Example:
        >>> class MyPipeline(BasePipeline):
        ...     @property
        ...     def steps(self) -> list[PipelineStep]:
        ...         return [PipelineStep("step1", "main")]
        ...
        ...     async def run(self, input: str) -> PipelineResult:
        ...         ...
    """

    def __init__(
        self,
        orchestrator: AgentOrchestrator,
        event_bus: EventBus | None = None,
    ) -> None:
        """Initialize the pipeline.

        Args:
            orchestrator: Agent orchestrator.
            event_bus: Event bus.
        """
        self._orchestrator = orchestrator
        self._event_bus = event_bus

    @property
    @abstractmethod
    def name(self) -> str:
        """Get pipeline name."""
        ...

    @property
    @abstractmethod
    def steps(self) -> list[PipelineStep]:
        """Get pipeline steps."""
        ...

    @abstractmethod
    async def run(self, input: str, **kwargs: Any) -> PipelineResult:
        """Run the pipeline.

        Args:
            input: Input for the pipeline.
            **kwargs: Additional arguments.

        Returns:
            PipelineResult with outputs.
        """
        ...

    async def run_step(
        self,
        step: PipelineStep,
        input: str,
        context: dict[str, Any] | None = None,
    ) -> tuple[bool, Any]:
        """Run a single pipeline step.

        Args:
            step: Step to run.
            input: Input for the step.
            context: Context from previous steps.

        Returns:
            Tuple of (success, output).
        """
        agent = self._orchestrator.get_agent(step.agent)
        if agent is None:
            logger.error(f"Agent not found: {step.agent}")
            return (False, f"Agent not found: {step.agent}")

        # Format prompt
        prompt = step.prompt_template.format(
            input=input,
            **(context or {}),
        ) if step.prompt_template else input

        try:
            response = await agent.run(prompt)
            return (True, response.content)
        except Exception as e:
            logger.exception(f"Error in step {step.name}: {e}")
            return (False, str(e))
