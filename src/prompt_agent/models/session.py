"""Session state management models."""

from typing import Optional

from pydantic import BaseModel, Field

from prompt_agent.models.benchmark import BenchmarkResult
from prompt_agent.models.prompt import TestCase, Variable


class IterationReport(BaseModel):
    """Report for a single iteration."""

    iteration: int = Field(..., description="Iteration number")
    strategy: str = Field(..., description="Strategy applied")
    score_before: Optional[int] = Field(None, description="Score before this iteration")
    score_after: int = Field(..., description="Score after this iteration")
    score_delta: Optional[int] = Field(None, description="Score change")
    tokens_used: int = Field(default=0, description="Tokens used in this iteration")
    action_taken: str = Field(..., description="What was done this iteration")


class TokenUsage(BaseModel):
    """Token usage tracking."""

    total_tokens: int = Field(default=0, description="Total tokens used")
    prompt_tokens: int = Field(default=0, description="Input tokens")
    completion_tokens: int = Field(default=0, description="Output tokens")
    by_agent: dict[str, int] = Field(
        default_factory=dict,
        description="Tokens used by each agent",
    )
    by_iteration: dict[int, int] = Field(
        default_factory=dict,
        description="Tokens used per iteration",
    )


class OptimizationSession(BaseModel):
    """Tracks the state of an optimization session."""

    session_id: str = Field(..., description="Unique session identifier")
    original_purpose: Optional[str] = Field(
        default=None,
        description="Original prompt description (if generating from scratch)",
    )
    original_prompt: Optional[str] = Field(
        default=None,
        description="Original prompt draft (if improving existing)",
    )
    current_prompt: str = Field(..., description="Current version of the prompt")
    variables: list[Variable] = Field(
        default_factory=list,
        description="Variables identified/defined for the prompt",
    )
    test_inputs: list[TestCase] = Field(
        default_factory=list,
        description="Test cases for evaluation",
    )
    benchmark_history: list[BenchmarkResult] = Field(
        default_factory=list,
        description="History of all evaluations",
    )
    iteration: int = Field(
        default=0,
        ge=0,
        description="Current iteration number",
    )
    strategies_tried: list[str] = Field(
        default_factory=list,
        description="Rewriting strategies that have been tried",
    )
    input_regenerations: int = Field(
        default=0,
        ge=0,
        description="Number of times inputs have been regenerated",
    )
    max_iterations: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Maximum allowed iterations",
    )
    run_model: str = Field(
        ...,
        description="Model used for running the prompt",
    )
    
    # Tracking
    token_usage: TokenUsage = Field(
        default_factory=TokenUsage,
        description="Token usage tracking",
    )
    iteration_reports: list[IterationReport] = Field(
        default_factory=list,
        description="Detailed report for each iteration",
    )

    @property
    def baseline_score(self) -> Optional[int]:
        """Get baseline (iteration 0) score."""
        if self.benchmark_history:
            return self.benchmark_history[0].overall
        return None

    @property
    def current_score(self) -> Optional[int]:
        """Get most recent score."""
        if self.benchmark_history:
            return self.benchmark_history[-1].overall
        return None

    @property
    def improvement(self) -> Optional[int]:
        """Get total improvement from baseline."""
        if len(self.benchmark_history) >= 2:
            baseline = self.baseline_score
            current = self.current_score
            if baseline is not None and current is not None:
                return current - baseline
        return None

    @property
    def is_complete(self) -> bool:
        """Check if optimization is complete."""
        return self.iteration >= self.max_iterations

    @property
    def mode(self) -> str:
        """Determine operation mode (generate or improve)."""
        if self.original_purpose:
            return "generate"
        elif self.original_prompt:
            return "improve"
        return "unknown"
    
    def add_iteration_report(
        self,
        iteration: int,
        strategy: str,
        score_after: int,
        tokens_used: int,
        action_taken: str,
    ) -> None:
        """Add a report for an iteration."""
        score_before = None
        score_delta = None
        
        if len(self.benchmark_history) >= 2:
            score_before = self.benchmark_history[-2].overall
            score_delta = score_after - score_before
        
        report = IterationReport(
            iteration=iteration,
            strategy=strategy,
            score_before=score_before,
            score_after=score_after,
            score_delta=score_delta,
            tokens_used=tokens_used,
            action_taken=action_taken,
        )
        self.iteration_reports.append(report)
    
    def add_tokens(
        self,
        total: int,
        prompt: int = 0,
        completion: int = 0,
        agent: str = "unknown",
        iteration: Optional[int] = None,
    ) -> None:
        """Track token usage."""
        self.token_usage.total_tokens += total
        self.token_usage.prompt_tokens += prompt
        self.token_usage.completion_tokens += completion
        
        # Track by agent
        if agent not in self.token_usage.by_agent:
            self.token_usage.by_agent[agent] = 0
        self.token_usage.by_agent[agent] += total
        
        # Track by iteration
        if iteration is not None:
            if iteration not in self.token_usage.by_iteration:
                self.token_usage.by_iteration[iteration] = 0
            self.token_usage.by_iteration[iteration] += total