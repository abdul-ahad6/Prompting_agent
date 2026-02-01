# Agent Evaluation System

This document describes the 4-pillar agent evaluation system for evaluating agentic workflows.

## Overview

The evaluation system uses **4 independent evaluators** that run in parallel to assess different aspects of agent performance:

1. **Efficiency Evaluator** - Measures workflow efficiency and path optimization
2. **Goal Achievement Evaluator** - Measures final result quality and intent satisfaction  
3. **Tool Correctness Evaluator** - Measures tool usage quality and interpretation
4. **Failure Points Evaluator** - Identifies and categorizes critical failures

Each evaluator produces detailed scores, justifications, and actionable insights. The system also calculates **quantitative metrics** programmatically from the logs.

## Running Evaluations

### Evaluate the Latest Log

```bash
# Run evaluation on the most recent log file
uv run python -m prompt_agent.eval.run_latest
```

### Evaluate a Specific Log

```python
import asyncio
from pathlib import Path
from prompt_agent.eval.orchestrator import evaluate_session

async def evaluate():
    log_file = Path("logs/prompt_agent_20260119_100000.log")
    evaluation = await evaluate_session(
        log_file=log_file,
        session_id="my-session-id",  # Optional
        agent_purpose="prompt engineering assistant",  # Optional
        agent_scope="create and optimize prompts",  # Optional
    )
    
    print(f"Overall Score: {evaluation.overall_assessment.overall_score}/10")
    print(f"Grade: {evaluation.overall_assessment.overall_grade}")
    print(f"Efficiency: {evaluation.scores.efficiency_score}/10")
    print(f"Goal Achievement: {evaluation.scores.goal_achievement_score}/10")
    print(f"Tool Correctness: {evaluation.scores.tool_correctness_score}/10")
    print(f"Has Critical Failures: {evaluation.scores.has_critical_failures}")
    
    return evaluation

asyncio.run(evaluate())
```

## Evaluation Output

The evaluation produces a comprehensive `SessionEvaluation` object with:

### Scores

```python
{
  "scores": {
    "efficiency_score": 6,
    "goal_achievement_score": 8,
    "tool_correctness_score": 7,
    "has_critical_failures": false
  }
}
```

### Overall Assessment

```python
{
  "overall_assessment": {
    "overall_score": 7.0,     # Weighted: 30% efficiency + 40% goal + 30% tool
    "overall_grade": "B",      # A+, A, B, C, D, F
    "pass_fail": "pass",       # pass >= 6.0 and no critical failures
    "confidence": 0.85         # Based on score consistency
  }
}
```

### Quantitative Metrics

```python
{
  "quantitative_metrics": {
    "conversation_turns": 12,
    "avg_output_tokens_per_turn": 450.0,
    "avg_tool_output_tokens": 320.0,
    "tool_call_count": 8,
    "time_to_completion_seconds": 145.0,
    "total_steps": 25,
    "tool_errors": 1,
    "unique_tools_used": 5,
    "artifact_count": 3
  }
}
```

### Detailed Evaluator Outputs

Each of the 4 evaluators provides detailed analysis:

#### 1. Efficiency Evaluation

```python
{
  "efficiency_score": 6,
  "efficiency_justification": "Moderate inefficiency detected...",
  "redundancy_patterns": [
    {
      "pattern_type": "repeated_tool_call",
      "step_indices": [5, 9, 13],
      "description": "Called list_prompts three times with identical parameters",
      "impact": "Added 2 unnecessary steps"
    }
  ],
  "optimal_path_deviation": "Agent took 15 steps vs estimated optimal of 10",
  "efficiency_keywords": ["redundant_queries", "backtracking"]
}
```

#### 2. Goal Achievement Evaluation

```python
{
  "goal_achievement_score": 8,
  "goal_achievement_justification": "User requested a summarization prompt...",
  "user_intent_analysis": {
    "extracted_intent": "Create a production-ready prompt template...",
    "requirements_identified": ["concise structure", "variable support"],
    "requirements_met": ["concise structure", "variable support"],
    "requirements_missed": []
  },
  "final_artifact_quality": {
    "completeness": 8,
    "correctness": 9,
    "production_readiness": 8,
    "quality_issues": ["Missing edge case handling for documents >10k tokens"]
  },
  "iterative_improvement": {
    "issues_identified": 2,
    "issues_fixed": 2,
    "final_state": "resolved"
  },
  "achievement_keywords": ["complete_requirements", "production_ready"],
  "blocking_issues": []
}
```

#### 3. Tool Correctness Evaluation

```python
{
  "tool_correctness_score": 7,
  "tool_correctness_justification": "Agent made 4 tool calls...",
  "tool_usage_analysis": [
    {
      "step_index": 2,
      "tool_name": "save_prompt",
      "usage_quality": "excellent",
      "parameter_correctness": 10,
      "output_interpretation": "correct",
      "action_taken": "Used returned version number in subsequent calls",
      "issues": []
    }
  ],
  "tool_selection_quality": {
    "appropriate_selections": 3,
    "questionable_selections": 1,
    "wrong_selections": 0,
    "missed_opportunities": ["Could have used get_examples tool"]
  },
  "interpretation_accuracy": {
    "correctly_interpreted": 4,
    "misinterpreted": 0,
    "ignored_results": 0
  },
  "tool_correctness_keywords": ["good_interpretation", "appropriate_tools"],
  "critical_tool_errors": []
}
```

#### 4. Failure Points Evaluation

```python
{
  "failure_points": [
    {
      "step_index": 4,
      "log_entry": {...},
      "step_type": "tool_call",
      "step_quality": "wrong",
      "severity": "high",
      "justification": "Agent selected wrong evaluation suite",
      "downstream_effect": "Steps 5-9 operated on incorrect metrics",
      "recovery_attempted": false,
      "recovery_successful": false
    }
  ],
  "failure_analysis": {
    "total_failures": 2,
    "critical_failures": 1,
    "recoverable_failures": 1,
    "unrecovered_failures": 1,
    "earliest_critical_failure": 4
  },
  "failure_categories": {
    "planning_failures": 0,
    "tool_usage_failures": 1,
    "interpretation_failures": 1,
    "reasoning_failures": 0,
    "other_failures": 0
  },
  "good_keywords": ["iterative_approach"],
  "bad_keywords": ["wrong_eval_suite", "misread_metrics"],
  "overall_failure_assessment": "critical_failures"
}
```

## Logging Requirements

For the evaluator to work properly, your agent must log events in the AgentRunEvent format:

```python
from prompt_agent.logging_config import log_event

# Log tool calls
log_event(
    logger,
    "tool_call",
    session_id=session_id,
    event_category="tool",
    tool_name="save_prompt",
    tool_args={"content": "...", "notes": "..."},
)

# Log tool results
log_event(
    logger,
    "tool_result",
    level=logging.INFO,
    session_id=session_id,
    event_category="tool",
    tool="save_prompt",
    result={"version": 1},
)

# Log agent reasoning
log_event(
    logger,
    "agent_step",
    session_id=session_id,
    event_category="agent",
    action="planning",
    reasoning="Decided to generate samples first...",
)

# Log user inputs
log_event(
    logger,
    "user_message",
    session_id=session_id,
    event_category="user",
    message="Create a prompt for...",
)

# Log artifact snapshots
log_event(
    logger,
    "artifact_snapshot",
    level=logging.INFO,
    session_id=session_id,
    event_category="artifact",
    artifact_type="prompt",
    artifact_version=1,
    artifact_data={
        "content": "...",
        "notes": "...",
    }
)
```

## Event Categories

All events must have an `event_category`:

- `"tool"` - Tool calls and results
- `"agent"` - Agent reasoning and decisions
- `"user"` - User inputs and messages
- `"artifact"` - Artifact snapshots (prompts, samples, evaluations, etc.)
- `"llm"` - LLM API calls (optional)

## Step Indexing

The evaluator automatically adds 0-based step indices to events:

- Step 0 = first event in log
- Step N = (N+1)th event in log
- Events are ordered chronologically by timestamp
- All evaluator justifications cite step indices

## Architecture

```
evaluate_session()
    │
    ├── Parse log file into events
    ├── Add step indices (0-based, chronological)
    ├── Extract metadata (session_id, agent_purpose, agent_scope)
    │
    ├── Run 4 evaluators in parallel:
    │   ├── evaluate_efficiency()
    │   ├── evaluate_goal_achievement()
    │   ├── evaluate_tool_correctness()
    │   └── evaluate_failure_points()
    │
    ├── Calculate quantitative metrics (programmatic)
    ├── Combine scores and assessments
    └── Return SessionEvaluation
```

## Customization

### Custom Agent Purpose/Scope

```python
evaluation = await evaluate_session(
    log_file=log_file,
    agent_purpose="message classification assistant",
    agent_scope="classify Instagram DMs into spam/partnership/other",
)
```

This helps the evaluators understand the agent's intent and evaluate accordingly.

### Accessing Raw Evaluator Outputs

```python
evaluation = await evaluate_session(log_file)

# Access individual evaluator outputs
efficiency = evaluation.evaluator_outputs.efficiency
goal_achievement = evaluation.evaluator_outputs.goal_achievement
tool_correctness = evaluation.evaluator_outputs.tool_correctness
failure_points = evaluation.evaluator_outputs.failure_points

# Example: Get all redundancy patterns
for pattern in efficiency.redundancy_patterns:
    print(f"{pattern.pattern_type} at steps {pattern.step_indices}")
    print(f"  Impact: {pattern.impact}")
```

## Saving Evaluations

Evaluations are automatically saved to:

1. **Artifact Store** - Indexed by session_id for retrieval
2. **JSON Report** - Written to `evals/eval_{session_id}_{timestamp}.json`

Access saved evaluations:

```python
from prompt_agent.storage import ArtifactStore

store = ArtifactStore()
evaluations = store.get_session_evaluations(session_id)
```

## Grading Scale

| Score | Grade | Description |
|-------|-------|-------------|
| 9-10  | A+    | Excellent performance, near-optimal |
| 8-9   | A     | Strong performance, minor issues |
| 7-8   | B     | Good performance, some inefficiencies |
| 6-7   | C     | Acceptable, notable issues |
| 5-6   | D     | Poor performance, significant problems |
| 0-5   | F     | Failed, critical issues |

**Pass/Fail Criteria:**
- Pass: Overall score >= 6.0 AND no critical failures
- Fail: Overall score < 6.0 OR has critical failures

## Benefits

1. **Independent optimization** - Each evaluator can be trained separately
2. **Specialized expertise** - Each evaluator is expert in its domain
3. **Parallel execution** - All evaluators run simultaneously (fast)
4. **Granular insights** - Detailed, domain-specific feedback
5. **Flexible weighting** - Adjust importance of each pillar
6. **Easier maintenance** - Update one evaluator without affecting others
7. **Clear separation** - LLM evaluators handle qualitative, code handles quantitative
8. **Type safety** - Pydantic schemas ensure consistent, validated outputs
9. **Precise referencing** - Step indexing allows exact citation of events

## Evaluation Types

### Capability Evals
Run on new or challenging scenarios to measure if the agent can handle new capabilities.

### Regression Evals
Run on previously successful scenarios to ensure new changes don't break existing functionality.
