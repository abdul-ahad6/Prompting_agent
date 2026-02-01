"""Custom evaluator configuration models."""

from typing import Any, Optional

from pydantic import BaseModel, Field


class EvaluatorConfig(BaseModel):
    """Configuration for a custom evaluator.
    
    Created by the main agent to define how to evaluate prompt outputs.
    """

    task_description: str = Field(
        ...,
        description="What the prompt is trying to accomplish",
    )
    
    scoring_rubric: dict[str, float] = Field(
        ...,
        description="Evaluation criteria with weights (must sum to 1.0)",
    )
    
    evaluation_instructions: str = Field(
        ...,
        description="Detailed instructions for evaluating outputs",
    )
    
    key_concerns: list[str] = Field(
        default_factory=list,
        description="Specific things to watch out for",
    )
    
    success_criteria: list[str] = Field(
        default_factory=list,
        description="What defines a successful output",
    )
    
    test_focus_areas: list[str] = Field(
        default_factory=list,
        description="Areas that need extra testing attention",
    )
    
    examples_of_good: list[str] = Field(
        default_factory=list,
        description="Examples of high-quality outputs",
    )
    
    examples_of_bad: list[str] = Field(
        default_factory=list,
        description="Examples of poor outputs to avoid",
    )
    
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata about this evaluator",
    )

    def validate_rubric(self) -> bool:
        """Check if rubric weights sum to approximately 1.0."""
        total = sum(self.scoring_rubric.values())
        return abs(total - 1.0) < 0.01
