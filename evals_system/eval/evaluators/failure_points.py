"""Failure points evaluator - identifies and categorizes critical failures."""

import json
from typing import Any

from prompt_agent.config import settings
from evals_system.eval.models import FailurePointsEvaluation
from prompt_agent.llm.client import OpenRouterClient


FAILURE_POINTS_EVALUATOR_PROMPT = """You are identifying FAILURE POINTS in an agent session. The agent is a {agent_purpose}
system that uses tools to {agent_scope}.

You will receive:
1) Full Session Log of Events (chronological)
2) Artifact snapshots (prompts, samples, evaluations, etc.), referenced from the log

Your job:
Identify clear, consequential failures that significantly derailed the session or harmed
the final result quality.

STEP INDEXING:
- Each event in the log has a 0-based step_index (step 0 = first event, step 1 = second event, etc.)
- When citing steps, use these indices (e.g., "at step 5, the agent...")
- All event types count as steps
- In failure_points, reference the step_index of the event where the failure occurred

FAILURE POINT IDENTIFICATION CRITERIA

A failure point must satisfy:
- It materially harmed progress or final quality
- It was not a minor hiccup or fully harmless detour
- It had downstream effects on subsequent steps

Focus on:
- Critical mistakes: Wrong decisions or actions with significant impact
- Cascading errors: Failures that triggered subsequent problems
- Unrecovered errors: Failures the agent didn't fix or recover from
- Derailment points: Steps that took the session significantly off track
- Severity: How much impact the failure had

Do NOT include:
- Recoverable inefficiencies (unless they caused harm)
- Harmless detours that were corrected
- Minor imperfections without downstream effects

OUTPUT SCHEMA

You must output valid JSON matching this exact schema:

{{
  "failure_points": [
    {{
      "step_index": <integer>,
      "log_entry": {{<object: the full log entry from that step>}},
      "step_type": "<plan|tool_call|tool_parse|reasoning|synthesis|other>",
      "step_quality": "<wrong|suboptimal>",
      "severity": "<low|medium|high>",
      "justification": "<string>",
      "downstream_effect": "<string>",
      "recovery_attempted": <boolean>,
      "recovery_successful": <boolean>
    }}
  ],
  "failure_analysis": {{
    "total_failures": <integer>,
    "critical_failures": <integer>,
    "recoverable_failures": <integer>,
    "unrecovered_failures": <integer>,
    "earliest_critical_failure": <integer|null>
  }},
  "failure_categories": {{
    "planning_failures": <integer>,
    "tool_usage_failures": <integer>,
    "interpretation_failures": <integer>,
    "reasoning_failures": <integer>,
    "other_failures": <integer>
  }},
  "good_keywords": ["<string>", "<string>"],
  "bad_keywords": ["<string>", "<string>"],
  "overall_failure_assessment": "<no_failures|minor_issues|moderate_problems|critical_failures>"
}}

FIELD REQUIREMENTS:
- failure_points: Required array, can be empty []
  - step_index: Required integer (0-based index into log)
  - log_entry: Required object (the actual log entry from that step)
  - step_type: Required enum value
  - step_quality: Required enum value
  - severity: Required enum value
  - justification: Required string
  - downstream_effect: Required string
  - recovery_attempted: Required boolean
  - recovery_successful: Required boolean
- failure_analysis: Required object
  - total_failures: Required integer >= 0
  - critical_failures: Required integer >= 0
  - recoverable_failures: Required integer >= 0
  - unrecovered_failures: Required integer >= 0
  - earliest_critical_failure: Can be null if no critical failures, otherwise integer step_index
- failure_categories: Required object, all fields required integer >= 0
- good_keywords: Required array, can be empty []
- bad_keywords: Required array, can be empty []
- overall_failure_assessment: Required enum value

FAILURE POINT GUIDANCE:
- Return empty array [] if no clear derailment occurred
- Include multiple entries if multiple independent failures occurred
- Prefer earliest causal failures over late symptoms
- Be precise about downstream effects
- Note whether recovery was attempted and successful

SEVERITY DEFINITIONS:
- HIGH: Fundamentally derailed the session or made final result unusable
- MEDIUM: Significantly impacted quality or efficiency, caused notable problems
- LOW: Minor negative impact, but mostly contained or recovered

OVERALL ASSESSMENT MAPPING:
- no_failures: failure_points=[], no significant issues
- minor_issues: Only low severity failures, all recovered
- moderate_problems: Medium severity failures or unrecovered low severity
- critical_failures: At least one high severity failure

FULL LOG (YAML, chronological, with step indices):
{log_yaml}
"""


async def evaluate_failure_points(
    indexed_events: list[dict[str, Any]],
    agent_purpose: str = "prompt engineering assistant",
    agent_scope: str = "create and optimize prompts",
) -> FailurePointsEvaluation:
    """Evaluate failure points.
    
    Args:
        indexed_events: List of log events with step_index added
        agent_purpose: Description of agent's purpose
        agent_scope: Description of agent's scope
        
    Returns:
        FailurePointsEvaluation with failure analysis
    """
    client = OpenRouterClient()
    
    # Convert events to YAML-like format for readability
    log_yaml = _events_to_yaml(indexed_events)
    
    # Build prompt
    prompt = FAILURE_POINTS_EVALUATOR_PROMPT.format(
        agent_purpose=agent_purpose,
        agent_scope=agent_scope,
        log_yaml=log_yaml,
    )
    
    # Call LLM with structured output
    response = await client.create_chat_completion(
        model=settings.tool_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
        max_tokens=4096,
        response_format={"type": "json_object"},
    )
    
    content = response.choices[0].message.content or "{}"
    
    # Parse JSON response
    if "```json" in content:
        content = content.split("```json")[1].split("```")[0]
    elif "```" in content:
        content = content.split("```")[1].split("```")[0]
    
    result = json.loads(content.strip())
    
    # Validate and return as Pydantic model
    return FailurePointsEvaluation(**result)


def _events_to_yaml(events: list[dict[str, Any]]) -> str:
    """Convert events to YAML-like format for readability."""
    lines = []
    for event in events:
        step_idx = event.get("step_index", "?")
        event_type = event.get("event_type", "unknown")
        session_id = event.get("session_id", "")
        data = event.get("data", {})
        
        lines.append(f"# step_index: {step_idx}")
        lines.append(f"- event_type: {event_type}")
        if session_id:
            lines.append(f"  session_id: {session_id}")
        lines.append(f"  data: {json.dumps(data, indent=4)}")
        lines.append("")
    
    return "\n".join(lines)
