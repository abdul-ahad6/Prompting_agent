"""Efficiency evaluator - measures workflow efficiency and path optimization."""

import json
from typing import Any

from prompt_agent.config import settings
from evals_system.eval.models import EfficiencyEvaluation
from prompt_agent.llm.client import OpenRouterClient


EFFICIENCY_EVALUATOR_PROMPT = """You are evaluating the EFFICIENCY of an agent session. The agent is a {agent_purpose}
system that uses tools to {agent_scope}.

You will receive:
1) Full Session Log of Events (chronological)
2) Artifact snapshots (prompts, samples, evaluations, etc.), referenced from the log

Your job:
Evaluate how efficiently the agent reached its goal by analyzing workflow optimization,
redundancy, and path efficiency.

STEP INDEXING:
- Each event in the log has a 0-based step_index (step 0 = first event, step 1 = second event, etc.)
- When citing steps, use these indices (e.g., "at step 5, the agent...")
- All event types count as steps

EFFICIENCY CRITERIA

Focus on:
- Redundant steps: Did the agent repeat actions unnecessarily?
- Backtracking: Did the agent undo or reverse previous work?
- Tool call efficiency: Were tools called multiple times with same/similar parameters?
- Workflow optimization: Did the agent take detours that didn't contribute to the goal?
- Information reuse: Did the agent fail to reuse information it already had?

Be critical and discriminating in your scoring.

OUTPUT SCHEMA

You must output valid JSON matching this exact schema:

{{
  "efficiency_score": <integer 0-10>,
  "efficiency_justification": "<string citing specific step_indices>",
  "redundancy_patterns": [
    {{
      "pattern_type": "<repeated_tool_call|backtracking|circular_reasoning|redundant_validation|other>",
      "step_indices": [<int>, <int>, <int>],
      "description": "<string>",
      "impact": "<string>"
    }}
  ],
  "optimal_path_deviation": "<string|null>",
  "efficiency_keywords": ["<string>", "<string>"]
}}

FIELD REQUIREMENTS:
- efficiency_score: Required integer 0-10
- efficiency_justification: Required string, must cite specific step_indices
- redundancy_patterns: Required array, can be empty []
  - pattern_type: Must be one of the enum values
  - step_indices: Required array of integers, can be empty []
  - description: Required string
  - impact: Required string
- optimal_path_deviation: Can be null if path was optimal, otherwise string description
- efficiency_keywords: Required array, can be empty []

SCORING GUIDE:
- 9-10: Near-optimal path, minimal redundancy
- 7-8: Efficient with minor detours
- 5-6: Moderate inefficiency, some redundant steps
- 3-4: Significant redundancy and backtracking
- 0-2: Highly inefficient, major circular patterns

FULL LOG (YAML, chronological, with step indices):
{log_yaml}
"""


async def evaluate_efficiency(
    indexed_events: list[dict[str, Any]],
    agent_purpose: str = "prompt engineering assistant",
    agent_scope: str = "create and optimize prompts",
) -> EfficiencyEvaluation:
    """Evaluate workflow efficiency.
    
    Args:
        indexed_events: List of log events with step_index added
        agent_purpose: Description of agent's purpose
        agent_scope: Description of agent's scope
        
    Returns:
        EfficiencyEvaluation with scores and analysis
    """
    client = OpenRouterClient()
    
    # Convert events to YAML-like format for readability
    log_yaml = _events_to_yaml(indexed_events)
    
    # Build prompt
    prompt = EFFICIENCY_EVALUATOR_PROMPT.format(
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
    return EfficiencyEvaluation(**result)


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
