"""Benchmark and evaluation result models."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class TestResult(BaseModel):
    """Result for a single test case."""

    test_case_id: str = Field(..., description="ID of the test case")
    input: dict[str, Any] = Field(..., description="Input variables used")
    output: str = Field(..., description="Model output for this test case")
    score: int = Field(..., ge=0, le=100, description="Score for this test case (0-100)")
    issues: list[str] = Field(
        default_factory=list,
        description="Issues identified in this test case",
    )


class BenchmarkResult(BaseModel):
    """Evaluation results for a prompt version."""

    iteration: int = Field(..., ge=0, description="Iteration number (0 = baseline)")
    prompt_version: str = Field(..., description="Version identifier of prompt tested")
    timestamp: datetime = Field(
        default_factory=datetime.now,
        description="When evaluation was performed",
    )

    # Scores (0-100)
    purpose_alignment: int = Field(
        ...,
        ge=0,
        le=100,
        description="Does output achieve stated purpose?",
    )
    instruction_following: int = Field(
        ...,
        ge=0,
        le=100,
        description="Follows instructions precisely?",
    )
    clarity: int = Field(
        ...,
        ge=0,
        le=100,
        description="Output is clear and well-structured?",
    )
    accuracy: int = Field(
        ...,
        ge=0,
        le=100,
        description="Information/reasoning is correct?",
    )
    consistency: int = Field(
        ...,
        ge=0,
        le=100,
        description="Consistent across test cases?",
    )
    overall: int = Field(
        ...,
        ge=0,
        le=100,
        description="Weighted average of all scores",
    )

    # Qualitative feedback
    strengths: list[str] = Field(
        default_factory=list,
        description="What the prompt does well",
    )
    weaknesses: list[str] = Field(
        default_factory=list,
        description="Areas for improvement",
    )
    suggestions: list[str] = Field(
        default_factory=list,
        description="Specific improvement suggestions",
    )

    # Per-test-case results
    test_results: list[TestResult] = Field(
        default_factory=list,
        description="Results for each test case",
    )

    # Issue flags
    issues_detected: dict[str, bool] = Field(
        default_factory=dict,
        description="Detected issues (bad_inputs, unclear_intent, model_limitation)",
    )

    @property
    def has_issues(self) -> bool:
        """Check if any issues were detected."""
        return any(self.issues_detected.values())
