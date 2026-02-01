"""Prompt-related data models."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class Variable(BaseModel):
    """Represents a dynamic variable in the prompt."""

    name: str = Field(..., description="Variable name")
    type: str = Field(
        ...,
        description="Variable type (string, int, float, list, object, etc.)",
    )
    description: str = Field(..., description="What this variable represents")
    examples: list[str] = Field(
        default_factory=list,
        description="Example values for this variable",
    )
    required: bool = Field(default=True, description="Whether variable is required")


class TestCase(BaseModel):
    """Test input for prompt evaluation."""

    id: str = Field(..., description="Unique identifier for this test case")
    inputs: dict[str, Any] = Field(..., description="Variable name to value mapping")
    description: str = Field(..., description="What this test case covers")
    category: Literal["typical", "edge_case", "stress_test"] = Field(
        ...,
        description="Category of test case",
    )


class RewrittenPrompt(BaseModel):
    """Result of prompt rewriting."""

    content: str = Field(..., description="Full XML-formatted prompt")
    version: str = Field(..., description="Version identifier (e.g., 'v1', 'v2')")
    strategy_used: str = Field(
        ...,
        description="Which rewriting strategy was applied",
    )
    changes_made: list[str] = Field(
        ...,
        description="List of specific changes made in this rewrite",
    )
    rationale: str = Field(
        ...,
        description="Why these changes were made",
    )
    timestamp: datetime = Field(
        default_factory=datetime.now,
        description="When this version was created",
    )
