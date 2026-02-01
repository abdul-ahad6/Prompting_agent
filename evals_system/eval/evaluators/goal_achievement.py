"""Goal achievement evaluator - measures final result quality and intent satisfaction."""

import json
from typing import Any

from prompt_agent.config import settings
from evals_system.eval.models import GoalAchievementEvaluation
from prompt_agent.llm.client import OpenRouterClient


GOAL_ACHIEVEMENT_EVALUATOR_PROMPT = """You are evaluating the GOAL ACHIEVEMENT of an agent session. The agent is a {agent_purpose}
system that uses tools to {agent_scope}.

You will receive:
1) Full Session Log of Events (chronological)
2) Artifact snapshots (prompts, samples, evaluations, etc.), referenced from the log

Your job:
Evaluate how well the final output satisfied the user's original intent and requirements.

STEP INDEXING:
- Each event in the log has a 0-based step_index (step 0 = first event, step 1 = second event, etc.)
- When citing steps, use these indices (e.g., "at step 5, the agent...")
- All event types count as steps

GOAL ACHIEVEMENT CRITERIA

Focus on:
- Intent satisfaction: Did the output solve the user's problem?
- Completeness: Were all requirements addressed?
- Quality: Is the output production-ready and of high quality?
- Problem identification: Did the agent identify issues during workflow?
- Issue resolution: Were identified issues fixed?
- Scope alignment: Did the agent stay focused on the goal?

Be critical and discriminating in your scoring.

OUTPUT SCHEMA

You must output valid JSON matching this exact schema:

{{
  "goal_achievement_score": <integer 0-10>,
  "goal_achievement_justification": "<string citing specific step_indices and artifacts>",
  "user_intent_analysis": {{
    "extracted_intent": "<string>",
    "requirements_identified": ["<string>", "<string>"],
    "requirements_met": ["<string>", "<string>"],
    "requirements_missed": ["<string>", "<string>"]
  }},
  "final_artifact_quality": {{
    "completeness": <integer 0-10>,
    "correctness": <integer 0-10>,
    "production_readiness": <integer 0-10>,
    "quality_issues": ["<string>", "<string>"]
  }} | null,
  "iterative_improvement": {{
    "issues_identified": <integer>,
    "issues_fixed": <integer>,
    "final_state": "<resolved|partially_resolved|unresolved|not_applicable>"
  }},
  "achievement_keywords": ["<string>", "<string>"],
  "blocking_issues": ["<string>", "<string>"]
}}

FIELD REQUIREMENTS:
- goal_achievement_score: Required integer 0-10
- goal_achievement_justification: Required string, must cite specific steps and artifacts
- user_intent_analysis: Required object
  - extracted_intent: Required string
  - requirements_identified: Required array, can be empty []
  - requirements_met: Required array, can be empty []
  - requirements_missed: Required array, can be empty []
- final_artifact_quality: Can be null if no artifact produced, otherwise required object
  - completeness: Required integer 0-10
  - correctness: Required integer 0-10
  - production_readiness: Required integer 0-10
  - quality_issues: Required array, can be empty []
- iterative_improvement: Required object
  - issues_identified: Required integer >= 0
  - issues_fixed: Required integer >= 0
  - final_state: Required enum value
- achievement_keywords: Required array, can be empty []
- blocking_issues: Required array, can be empty []

REQUIREMENTS FIELD GUIDANCE:
- Empty requirements_identified=[]: User intent too vague to extract specific requirements
- Empty requirements_met=[]: No requirements were satisfied (low score expected)
- Empty requirements_missed=[]: All requirements were satisfied (high score expected)
- Empty blocking_issues=[]: No critical blockers preventing success

SCORING GUIDE:
- 9-10: Fully satisfies intent, production-ready, all requirements met (requirements_missed=[])
- 7-8: Satisfies core intent, minor issues or missing edge cases
- 5-6: Partially satisfies intent, notable gaps or quality issues
- 3-4: Minimal satisfaction, major requirements missed
- 0-2: Does not satisfy user intent (requirements_met=[] or nearly empty)

FULL LOG (YAML, chronological, with step indices):
{log_yaml}
"""


async def evaluate_goal_achievement(
    indexed_events: list[dict[str, Any]],
    agent_purpose: str = "prompt engineering assistant",
    agent_scope: str = "create and optimize prompts",
) -> GoalAchievementEvaluation:
    """Evaluate goal achievement.
    
    Args:
        indexed_events: List of log events with step_index added
        agent_purpose: Description of agent's purpose
        agent_scope: Description of agent's scope
        
    Returns:
        GoalAchievementEvaluation with scores and analysis
    """
    client = OpenRouterClient()
    
    # Convert events to YAML-like format for readability
    log_yaml = _events_to_yaml(indexed_events)
    
    # Build prompt
    prompt = GOAL_ACHIEVEMENT_EVALUATOR_PROMPT.format(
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
    return GoalAchievementEvaluation(**result)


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
