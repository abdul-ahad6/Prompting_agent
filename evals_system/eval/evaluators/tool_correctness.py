"""Tool correctness evaluator - measures tool usage quality and interpretation."""

import json
from typing import Any

from prompt_agent.config import settings
from evals_system.eval.models import ToolCorrectnessEvaluation
from prompt_agent.llm.client import OpenRouterClient


TOOL_CORRECTNESS_EVALUATOR_PROMPT = """You are evaluating the TOOL USAGE CORRECTNESS of an agent session. The agent is a {agent_purpose}
system that uses tools to {agent_scope}.

You will receive:
1) Full Session Log of Events (chronological)
2) Artifact snapshots (prompts, samples, evaluations, etc.), referenced from the log

Your job:
Evaluate how correctly and effectively the agent used tools throughout the session.

STEP INDEXING:
- Each event in the log has a 0-based step_index (step 0 = first event, step 1 = second event, etc.)
- When citing steps, use these indices (e.g., "at step 5, the agent...")
- All event types count as steps

TOOL CORRECTNESS CRITERIA

Focus on:
- Parameter appropriateness: Were tool parameters correct and well-chosen?
- Tool selection: Were the right tools selected for each task?
- Output interpretation: Did the agent correctly understand tool outputs?
- Action on results: Did the agent act appropriately on tool outputs?
- Error handling: Did the agent handle tool errors gracefully?
- Tool misuse: Were there any clear tool misuses or mistakes?

Be critical and discriminating in your scoring.

OUTPUT SCHEMA

You must output valid JSON matching this exact schema:

{{
  "tool_correctness_score": <integer 0-10>,
  "tool_correctness_justification": "<string citing specific step_indices>",
  "tool_usage_analysis": [
    {{
      "step_index": <integer>,
      "tool_name": "<string>",
      "usage_quality": "<excellent|good|acceptable|poor|wrong>",
      "parameter_correctness": <integer 0-10>,
      "output_interpretation": "<correct|partially_correct|misunderstood|ignored>",
      "action_taken": "<string>",
      "issues": ["<string>", "<string>"]
    }}
  ],
  "tool_selection_quality": {{
    "appropriate_selections": <integer>,
    "questionable_selections": <integer>,
    "wrong_selections": <integer>,
    "missed_opportunities": ["<string>", "<string>"]
  }},
  "interpretation_accuracy": {{
    "correctly_interpreted": <integer>,
    "misinterpreted": <integer>,
    "ignored_results": <integer>
  }},
  "tool_correctness_keywords": ["<string>", "<string>"],
  "critical_tool_errors": ["<string>", "<string>"]
}}

FIELD REQUIREMENTS:
- tool_correctness_score: Required integer 0-10
- tool_correctness_justification: Required string, must cite specific step_indices
- tool_usage_analysis: Required array, can be empty [] if no tools used
  - step_index: Required integer
  - tool_name: Required string
  - usage_quality: Required enum value
  - parameter_correctness: Required integer 0-10
  - output_interpretation: Required enum value
  - action_taken: Required string
  - issues: Required array, can be empty []
- tool_selection_quality: Required object
  - appropriate_selections: Required integer >= 0
  - questionable_selections: Required integer >= 0
  - wrong_selections: Required integer >= 0
  - missed_opportunities: Required array, can be empty []
- interpretation_accuracy: Required object
  - correctly_interpreted: Required integer >= 0
  - misinterpreted: Required integer >= 0
  - ignored_results: Required integer >= 0
- tool_correctness_keywords: Required array, can be empty []
- critical_tool_errors: Required array, can be empty []

SCORING GUIDE:
- 9-10: Excellent tool usage, correct parameters, proper interpretation
- 7-8: Good tool usage, minor parameter issues or interpretation gaps
- 5-6: Acceptable usage, some misinterpretations or parameter mistakes
- 3-4: Poor usage, multiple misuses or misinterpretations
- 0-2: Severe tool misuse, wrong tools, failed interpretations

FULL LOG (YAML, chronological, with step indices):
{log_yaml}
"""


async def evaluate_tool_correctness(
    indexed_events: list[dict[str, Any]],
    agent_purpose: str = "prompt engineering assistant",
    agent_scope: str = "create and optimize prompts",
) -> ToolCorrectnessEvaluation:
    """Evaluate tool correctness.
    
    Args:
        indexed_events: List of log events with step_index added
        agent_purpose: Description of agent's purpose
        agent_scope: Description of agent's scope
        
    Returns:
        ToolCorrectnessEvaluation with scores and analysis
    """
    client = OpenRouterClient()
    
    # Convert events to YAML-like format for readability
    log_yaml = _events_to_yaml(indexed_events)
    
    # Build prompt
    prompt = TOOL_CORRECTNESS_EVALUATOR_PROMPT.format(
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
    return ToolCorrectnessEvaluation(**result)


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
