"""
Review pipeline.

This module provides the ReviewPipeline for code review workflows.
"""

from __future__ import annotations

import logging
from typing import Any

from clia.agents.pipelines.base import BasePipeline, PipelineResult, PipelineStep

__all__ = ["ReviewPipeline"]

logger = logging.getLogger(__name__)


class ReviewPipeline(BasePipeline):
    """Pipeline for code review with optional auto-fix.

    Workflow:
    1. Analyze code
    2. Generate review feedback
    3. Optionally generate fixes

    Example:
        >>> pipeline = ReviewPipeline(orchestrator)
        >>> result = await pipeline.run(code, auto_fix=True)
    """

    @property
    def name(self) -> str:
        """Get pipeline name."""
        return "review"

    @property
    def steps(self) -> list[PipelineStep]:
        """Get pipeline steps."""
        return [
            PipelineStep(
                name="analyze",
                agent="review",
                prompt_template="""
Analyze this code for issues and improvements:

{input}

Look for:
1. Bugs and logic errors
2. Security vulnerabilities
3. Performance issues
4. Code style violations
5. Best practice violations
6. Documentation gaps
""",
            ),
            PipelineStep(
                name="review",
                agent="review",
                prompt_template="""
Based on the analysis, provide a detailed code review:

{analysis}

Original code:
{code}

Format as:
1. Summary
2. Critical issues (if any)
3. Suggestions
4. Positive aspects
""",
            ),
            PipelineStep(
                name="fix",
                agent="coding",
                prompt_template="""
Fix the issues identified in this review:

{review}

Original code:
{code}

Provide the corrected code with explanations.
""",
                required=False,
            ),
        ]

    async def run(self, input: str, **kwargs: Any) -> PipelineResult:
        """Run the review pipeline.

        Args:
            input: Code to review.
            **kwargs: Additional arguments.
                - auto_fix: Whether to generate fixes (default: False).

        Returns:
            PipelineResult with review and optional fixes.
        """
        outputs: dict[str, Any] = {}
        errors: dict[str, str] = {}
        auto_fix = kwargs.get("auto_fix", False)

        # Step 1: Analyze
        success, analysis = await self.run_step(
            self.steps[0],
            input,
        )
        if not success:
            errors["analyze"] = analysis
            return PipelineResult(success=False, outputs=outputs, errors=errors)
        outputs["analysis"] = analysis

        # Step 2: Review
        success, review = await self.run_step(
            self.steps[1],
            input,
            context={"analysis": analysis, "code": input},
        )
        if not success:
            errors["review"] = review
            return PipelineResult(success=False, outputs=outputs, errors=errors)
        outputs["review"] = review

        # Step 3: Fix (optional)
        if auto_fix:
            success, fix = await self.run_step(
                self.steps[2],
                input,
                context={"review": review, "code": input},
            )
            if success:
                outputs["fix"] = fix
            else:
                errors["fix"] = fix

        return PipelineResult(
            success=len(errors) == 0,
            outputs=outputs,
            errors=errors,
            metadata={"auto_fix": auto_fix},
        )
