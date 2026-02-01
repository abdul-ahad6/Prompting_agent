"""Pydantic models for the 4-pillar agent evaluation system."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


# ============================================================================
# Base Models
# ============================================================================

class AgentRunEvent(BaseModel):
    """Base model for all agent session events."""
    
    session_id: str
    timestamp: datetime
    event_type: str
    event_category: Literal["tool", "agent", "user", "artifact", "llm"]
    step_index: int | None = None  # Added during evaluation preparation
    data: dict
    metadata: dict = Field(default_factory=dict)


# ============================================================================
# 1. EFFICIENCY EVALUATOR
# ============================================================================

class RedundancyPattern(BaseModel):
    """Pattern of redundancy detected in agent workflow."""
    
    pattern_type: Literal[
        "repeated_tool_call",
        "backtracking",
        "circular_reasoning",
        "redundant_validation",
        "other"
    ]
    step_indices: list[int]
    description: str
    impact: str


class EfficiencyEvaluation(BaseModel):
    """Efficiency evaluation output."""
    
    efficiency_score: int = Field(..., ge=0, le=10)
    efficiency_justification: str
    redundancy_patterns: list[RedundancyPattern]
    optimal_path_deviation: str | None
    efficiency_keywords: list[str]


# ============================================================================
# 2. GOAL ACHIEVEMENT EVALUATOR
# ============================================================================

class UserIntentAnalysis(BaseModel):
    """Analysis of user intent and requirements."""
    
    extracted_intent: str
    requirements_identified: list[str]
    requirements_met: list[str]
    requirements_missed: list[str]


class FinalArtifactQuality(BaseModel):
    """Quality assessment of final artifact."""
    
    completeness: int = Field(..., ge=0, le=10)
    correctness: int = Field(..., ge=0, le=10)
    production_readiness: int = Field(..., ge=0, le=10)
    quality_issues: list[str]


class IterativeImprovement(BaseModel):
    """Assessment of iterative improvement during session."""
    
    issues_identified: int = Field(..., ge=0)
    issues_fixed: int = Field(..., ge=0)
    final_state: Literal["resolved", "partially_resolved", "unresolved", "not_applicable"]


class GoalAchievementEvaluation(BaseModel):
    """Goal achievement evaluation output."""
    
    goal_achievement_score: int = Field(..., ge=0, le=10)
    goal_achievement_justification: str
    user_intent_analysis: UserIntentAnalysis
    final_artifact_quality: FinalArtifactQuality | None
    iterative_improvement: IterativeImprovement
    achievement_keywords: list[str]
    blocking_issues: list[str]


# ============================================================================
# 3. TOOL CORRECTNESS EVALUATOR
# ============================================================================

class ToolUsageEntry(BaseModel):
    """Analysis of a single tool usage."""
    
    step_index: int
    tool_name: str
    usage_quality: Literal["excellent", "good", "acceptable", "poor", "wrong"]
    parameter_correctness: int = Field(..., ge=0, le=10)
    output_interpretation: Literal["correct", "partially_correct", "misunderstood", "ignored"]
    action_taken: str
    issues: list[str]


class ToolSelectionQuality(BaseModel):
    """Assessment of tool selection decisions."""
    
    appropriate_selections: int = Field(..., ge=0)
    questionable_selections: int = Field(..., ge=0)
    wrong_selections: int = Field(..., ge=0)
    missed_opportunities: list[str]


class InterpretationAccuracy(BaseModel):
    """Accuracy of tool output interpretation."""
    
    correctly_interpreted: int = Field(..., ge=0)
    misinterpreted: int = Field(..., ge=0)
    ignored_results: int = Field(..., ge=0)


class ToolCorrectnessEvaluation(BaseModel):
    """Tool correctness evaluation output."""
    
    tool_correctness_score: int = Field(..., ge=0, le=10)
    tool_correctness_justification: str
    tool_usage_analysis: list[ToolUsageEntry]
    tool_selection_quality: ToolSelectionQuality
    interpretation_accuracy: InterpretationAccuracy
    tool_correctness_keywords: list[str]
    critical_tool_errors: list[str]


# ============================================================================
# 4. FAILURE POINTS EVALUATOR
# ============================================================================

class FailurePoint(BaseModel):
    """A single failure point in the agent workflow."""
    
    step_index: int
    log_entry: dict
    step_type: Literal["plan", "tool_call", "tool_parse", "reasoning", "synthesis", "other"]
    step_quality: Literal["wrong", "suboptimal"]
    severity: Literal["low", "medium", "high"]
    justification: str
    downstream_effect: str
    recovery_attempted: bool
    recovery_successful: bool


class FailureAnalysis(BaseModel):
    """Statistical analysis of failures."""
    
    total_failures: int = Field(..., ge=0)
    critical_failures: int = Field(..., ge=0)
    recoverable_failures: int = Field(..., ge=0)
    unrecovered_failures: int = Field(..., ge=0)
    earliest_critical_failure: int | None


class FailureCategories(BaseModel):
    """Categorization of failures by type."""
    
    planning_failures: int = Field(..., ge=0)
    tool_usage_failures: int = Field(..., ge=0)
    interpretation_failures: int = Field(..., ge=0)
    reasoning_failures: int = Field(..., ge=0)
    other_failures: int = Field(..., ge=0)


class FailurePointsEvaluation(BaseModel):
    """Failure points evaluation output."""
    
    failure_points: list[FailurePoint]
    failure_analysis: FailureAnalysis
    failure_categories: FailureCategories
    good_keywords: list[str]
    bad_keywords: list[str]
    overall_failure_assessment: Literal["no_failures", "minor_issues", "moderate_problems", "critical_failures"]


# ============================================================================
# QUANTITATIVE METRICS
# ============================================================================

class QuantitativeMetrics(BaseModel):
    """Programmatically calculated metrics from logs."""
    
    conversation_turns: int
    avg_output_tokens_per_turn: float
    avg_tool_output_tokens: float
    tool_call_count: int
    time_to_completion_seconds: float
    total_steps: int
    tool_errors: int
    unique_tools_used: int
    artifact_count: int


# ============================================================================
# SESSION EVALUATION (Combined Output)
# ============================================================================

class SessionScores(BaseModel):
    """Aggregate scores from all evaluators."""
    
    efficiency_score: int
    goal_achievement_score: int
    tool_correctness_score: int
    has_critical_failures: bool


class OverallAssessment(BaseModel):
    """Overall session assessment."""
    
    overall_score: float
    overall_grade: str
    pass_fail: Literal["pass", "fail"]
    confidence: float = Field(..., ge=0.0, le=1.0)


class EvaluatorOutputs(BaseModel):
    """All evaluator outputs combined."""
    
    efficiency: EfficiencyEvaluation
    goal_achievement: GoalAchievementEvaluation
    tool_correctness: ToolCorrectnessEvaluation
    failure_points: FailurePointsEvaluation


class SessionEvaluation(BaseModel):
    """Complete session evaluation result."""
    
    session_id: str
    timestamp: datetime
    log_file: str
    
    scores: SessionScores
    overall_assessment: OverallAssessment
    quantitative_metrics: QuantitativeMetrics
    evaluator_outputs: EvaluatorOutputs
    
    # Metadata
    agent_purpose: str | None = None
    agent_scope: str | None = None
