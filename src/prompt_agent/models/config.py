"""Configuration input models."""

from typing import Any, Optional

from pydantic import BaseModel, Field, model_validator

from prompt_agent.models.prompt import TestCase, Variable


class CustomBenchmarks(BaseModel):
    """Custom evaluation criteria provided by user."""

    max_words: Optional[int] = Field(
        default=None,
        ge=1,
        description="Maximum word count for outputs",
    )
    must_include_cta: Optional[bool] = Field(
        default=None,
        description="Must include call-to-action",
    )
    tone: Optional[str] = Field(
        default=None,
        description="Expected tone (e.g., 'professional yet approachable')",
    )
    custom_criteria: list[str] = Field(
        default_factory=list,
        description="Additional custom criteria to check",
    )


class OptimizationConfig(BaseModel):
    """Input configuration for prompt optimization."""

    # Either purpose OR prompt is required
    purpose: Optional[str] = Field(
        default=None,
        description="Free-form description of prompt intent (for generation)",
    )
    prompt: Optional[str] = Field(
        default=None,
        description="Existing prompt draft to improve",
    )

    # Required fields
    variables: list[Variable] = Field(
        default_factory=list,
        description="Variable definitions with name, type, description",
    )
    run_model: str = Field(
        ...,
        description="OpenRouter model identifier for running the prompt",
    )

    # Optional fields
    samples: list[dict[str, Any]] = Field(
        default_factory=list,
        description="User-provided test data for variables",
    )
    benchmarks: Optional[CustomBenchmarks] = Field(
        default=None,
        description="Custom evaluation criteria",
    )
    known_problems: list[str] = Field(
        default_factory=list,
        description="Known issues or problems to address during optimization",
    )
    output_schema: Optional[dict[str, Any]] = Field(
        default=None,
        description="JSON schema for structured output format (optional)",
    )
    max_iterations: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Maximum optimization iterations",
    )
    num_test_cases: Optional[int] = Field(
        default=None,
        description="Number of test cases to generate (None = auto-determine 20-50 based on complexity)",
    )
    output_file: Optional[str] = Field(
        default=None,
        description="Path to save final prompt (None = stdout)",
    )

    @model_validator(mode="after")
    def validate_purpose_or_prompt(self) -> "OptimizationConfig":
        """Ensure either purpose or prompt is provided."""
        if not self.purpose and not self.prompt:
            raise ValueError("Either 'purpose' or 'prompt' must be provided")
        if self.purpose and self.prompt:
            raise ValueError("Provide either 'purpose' OR 'prompt', not both")
        return self

    @property
    def mode(self) -> str:
        """Determine operation mode."""
        return "generate" if self.purpose else "improve"
