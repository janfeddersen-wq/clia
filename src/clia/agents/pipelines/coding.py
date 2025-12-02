"""
Coding pipeline.

This module provides the CodingPipeline for structured code generation:
Task → Tests → Code → Review
"""

from __future__ import annotations

import logging
from typing import Any

from clia.agents.pipelines.base import BasePipeline, PipelineResult, PipelineStep

__all__ = ["CodingPipeline"]

logger = logging.getLogger(__name__)


class CodingPipeline(BasePipeline):
    """Pipeline for code generation with TDD approach.

    Workflow:
    1. Analyze task and create spec
    2. Generate tests first
    3. Generate implementation
    4. Review and iterate

    Example:
        >>> pipeline = CodingPipeline(orchestrator)
        >>> result = await pipeline.run("Create a function to calculate factorial")
    """

    @property
    def name(self) -> str:
        """Get pipeline name."""
        return "coding"

    @property
    def steps(self) -> list[PipelineStep]:
        """Get pipeline steps."""
        return [
            PipelineStep(
                name="analyze",
                agent="main",
                prompt_template="""
Analyze the following coding task and create a specification:

{input}

Provide:
1. Clear requirements
2. Input/output specification
3. Edge cases to consider
4. Suggested approach
""",
            ),
            PipelineStep(
                name="tests",
                agent="test",
                prompt_template="""
Based on this specification, write comprehensive tests:

{spec}

Write tests that:
1. Cover all requirements
2. Include edge cases
3. Test error conditions
4. Follow testing best practices
""",
            ),
            PipelineStep(
                name="implement",
                agent="coding",
                prompt_template="""
Implement code to pass these tests:

{tests}

Original specification:
{spec}

Write clean, well-documented code that:
1. Passes all tests
2. Follows best practices
3. Is maintainable
""",
            ),
            PipelineStep(
                name="review",
                agent="review",
                prompt_template="""
Review this implementation:

{code}

Tests:
{tests}

Specification:
{spec}

Provide feedback on:
1. Correctness
2. Code quality
3. Best practices
4. Suggested improvements
""",
            ),
        ]

    async def run(self, input: str, **kwargs: Any) -> PipelineResult:
        """Run the coding pipeline.

        Args:
            input: Task description.
            **kwargs: Additional arguments.

        Returns:
            PipelineResult with generated code.
        """
        outputs: dict[str, Any] = {}
        errors: dict[str, str] = {}

        # Step 1: Analyze
        success, spec = await self.run_step(
            self.steps[0],
            input,
        )
        if not success:
            errors["analyze"] = spec
            return PipelineResult(success=False, outputs=outputs, errors=errors)
        outputs["spec"] = spec

        # Step 2: Generate tests
        success, tests = await self.run_step(
            self.steps[1],
            input,
            context={"spec": spec},
        )
        if not success:
            errors["tests"] = tests
            return PipelineResult(success=False, outputs=outputs, errors=errors)
        outputs["tests"] = tests

        # Step 3: Implement
        success, code = await self.run_step(
            self.steps[2],
            input,
            context={"spec": spec, "tests": tests},
        )
        if not success:
            errors["implement"] = code
            return PipelineResult(success=False, outputs=outputs, errors=errors)
        outputs["code"] = code

        # Step 4: Review
        max_iterations = kwargs.get("review_iterations", 2)
        for i in range(max_iterations):
            success, review = await self.run_step(
                self.steps[3],
                input,
                context={"spec": spec, "tests": tests, "code": code},
            )

            if not success:
                errors[f"review_{i}"] = review
                break

            outputs[f"review_{i}"] = review

            # Check if review passes
            if self._review_passes(review):
                break

            # Iterate on code based on review
            success, code = await self.run_step(
                self.steps[2],
                f"Improve this code based on review:\n\n{review}\n\nCurrent code:\n{code}",
                context={"spec": spec, "tests": tests},
            )
            if success:
                outputs["code"] = code

        return PipelineResult(
            success=len(errors) == 0,
            outputs=outputs,
            errors=errors,
            metadata={"iterations": i + 1 if "i" in dir() else 1},
        )

    def _review_passes(self, review: str) -> bool:
        """Check if review indicates code passes.

        Args:
            review: Review text.

        Returns:
            True if code passes review.
        """
        # Simple heuristic - look for approval indicators
        approval_indicators = [
            "looks good",
            "approved",
            "no issues",
            "well done",
            "clean code",
            "passes review",
        ]

        review_lower = review.lower()
        return any(indicator in review_lower for indicator in approval_indicators)
