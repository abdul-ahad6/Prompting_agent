"""Orchestration module - runs all 4 evaluators in parallel and combines results."""

import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from evals_system.eval.evaluators.efficiency import evaluate_efficiency
from evals_system.eval.evaluators.failure_points import evaluate_failure_points
from evals_system.eval.evaluators.goal_achievement import evaluate_goal_achievement
from evals_system.eval.evaluators.tool_correctness import evaluate_tool_correctness
from evals_system.eval.models import (
    EvaluatorOutputs,
    OverallAssessment,
    SessionEvaluation,
    SessionScores,
)
from evals_system.eval.quantitative import calculate_quantitative_metrics
from prompt_agent.logging_config import get_logger

logger = get_logger("eval.orchestrator")


def add_step_indices(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Add 0-based step_index to each event in chronological order.
    
    Args:
        events: List of log events
        
    Returns:
        List of events with step_index added
    """
    indexed_events = []
    
    # Sort by timestamp to ensure chronological order
    sorted_events = sorted(
        events,
        key=lambda x: x.get("timestamp", "")
    )
    
    # Add step index
    for idx, event in enumerate(sorted_events):
        event["step_index"] = idx
        indexed_events.append(event)
    
    return indexed_events


def extract_session_metadata(events: list[dict[str, Any]]) -> dict[str, str | None]:
    """Extract session-level metadata from events.
    
    Args:
        events: List of log events
        
    Returns:
        Dictionary with agent_purpose and agent_scope
    """
    # Try to infer agent purpose from first user message
    agent_purpose = "prompt engineering assistant"
    agent_scope = "create and optimize prompts"
    
    for event in events:
        if event.get("event_type") == "user_message":
            data = event.get("data", {})
            message = data.get("message", "")
            
            # Extract hints about purpose from user message
            if "classify" in message.lower():
                agent_purpose = "message classification assistant"
                agent_scope = "classify messages into categories"
            elif "summarize" in message.lower() or "summary" in message.lower():
                agent_purpose = "text summarization assistant"
                agent_scope = "create summaries of text content"
            
            break
    
    return {
        "agent_purpose": agent_purpose,
        "agent_scope": agent_scope,
    }


async def evaluate_session(
    log_file: Path,
    session_id: str | None = None,
    agent_purpose: str | None = None,
    agent_scope: str | None = None,
) -> SessionEvaluation:
    """Run all four evaluators on a session log file.
    
    Args:
        log_file: Path to log file
        session_id: Optional session ID (extracted from log if not provided)
        agent_purpose: Optional agent purpose description
        agent_scope: Optional agent scope description
        
    Returns:
        Complete SessionEvaluation with all scores and analysis
    """
    logger.info(f"Starting evaluation of log file: {log_file}")
    
    # Parse log file
    events = _parse_log_file(log_file)
    logger.info(f"Parsed {len(events)} events from log")
    
    # Extract session ID if not provided
    if session_id is None:
        session_id = _extract_session_id(events)
        logger.info(f"Extracted session_id: {session_id}")
    
    # Extract metadata if not provided
    if agent_purpose is None or agent_scope is None:
        metadata = extract_session_metadata(events)
        agent_purpose = agent_purpose or metadata["agent_purpose"]
        agent_scope = agent_scope or metadata["agent_scope"]
        logger.info(f"Using agent_purpose: {agent_purpose}, agent_scope: {agent_scope}")
    
    # Add step indices
    indexed_events = add_step_indices(events)
    logger.info(f"Added step indices to {len(indexed_events)} events")
    
    # Run all evaluators in parallel
    logger.info("Running all 4 evaluators in parallel...")
    efficiency_eval, goal_eval, tool_eval, failure_eval = await asyncio.gather(
        evaluate_efficiency(indexed_events, agent_purpose, agent_scope),
        evaluate_goal_achievement(indexed_events, agent_purpose, agent_scope),
        evaluate_tool_correctness(indexed_events, agent_purpose, agent_scope),
        evaluate_failure_points(indexed_events, agent_purpose, agent_scope),
    )
    logger.info("All evaluators completed")
    
    # Calculate quantitative metrics
    logger.info("Calculating quantitative metrics...")
    quantitative_metrics = calculate_quantitative_metrics(indexed_events)
    
    # Combine scores
    scores = SessionScores(
        efficiency_score=efficiency_eval.efficiency_score,
        goal_achievement_score=goal_eval.goal_achievement_score,
        tool_correctness_score=tool_eval.tool_correctness_score,
        has_critical_failures=(
            failure_eval.overall_failure_assessment == "critical_failures"
        ),
    )
    
    # Calculate overall assessment
    overall_score = (
        efficiency_eval.efficiency_score * 0.3
        + goal_eval.goal_achievement_score * 0.4
        + tool_eval.tool_correctness_score * 0.3
    )
    
    # Determine grade
    if overall_score >= 9:
        grade = "A+"
    elif overall_score >= 8:
        grade = "A"
    elif overall_score >= 7:
        grade = "B"
    elif overall_score >= 6:
        grade = "C"
    elif overall_score >= 5:
        grade = "D"
    else:
        grade = "F"
    
    # Determine pass/fail
    pass_fail = "pass" if overall_score >= 6 and not scores.has_critical_failures else "fail"
    
    # Calculate confidence (based on consistency of scores)
    score_variance = (
        (efficiency_eval.efficiency_score - overall_score) ** 2
        + (goal_eval.goal_achievement_score - overall_score) ** 2
        + (tool_eval.tool_correctness_score - overall_score) ** 2
    ) / 3
    confidence = max(0.5, 1.0 - (score_variance / 10))  # Higher variance = lower confidence
    
    overall_assessment = OverallAssessment(
        overall_score=round(overall_score, 1),
        overall_grade=grade,
        pass_fail=pass_fail,
        confidence=round(confidence, 2),
    )
    
    # Combine evaluator outputs
    evaluator_outputs = EvaluatorOutputs(
        efficiency=efficiency_eval,
        goal_achievement=goal_eval,
        tool_correctness=tool_eval,
        failure_points=failure_eval,
    )
    
    # Create final evaluation
    evaluation = SessionEvaluation(
        session_id=session_id,
        timestamp=datetime.utcnow(),
        log_file=str(log_file),
        scores=scores,
        overall_assessment=overall_assessment,
        quantitative_metrics=quantitative_metrics,
        evaluator_outputs=evaluator_outputs,
        agent_purpose=agent_purpose,
        agent_scope=agent_scope,
    )
    
    logger.info(f"Evaluation complete - Overall score: {overall_score:.1f}, Grade: {grade}")
    return evaluation


def _parse_log_file(log_file: Path) -> list[dict[str, Any]]:
    """Parse log file into structured events."""
    events = []
    
    with log_file.open("r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            
            # Skip empty lines
            if not line:
                continue
            
            # Skip lines that are clearly not JSON (tracebacks, etc.)
            if not line.startswith("{"):
                continue
            
            # Skip lines that don't end with } (incomplete JSON)
            if not line.endswith("}"):
                continue
            
            try:
                entry = json.loads(line)
                
                # Must have basic log structure
                if not isinstance(entry, dict):
                    continue
                
                # Parse message field if it's a JSON string
                message = entry.get("message")
                if isinstance(message, str):
                    # Try to parse as JSON
                    try:
                        message = json.loads(message)
                    except json.JSONDecodeError:
                        # If it's not JSON, treat as plain text
                        # Skip non-event messages (startup messages, etc.)
                        if "event_type" not in message:
                            continue
                        message = {"text": message}
                
                # Restructure as AgentRunEvent-compatible format
                event = {
                    "timestamp": entry.get("time", ""),
                    "level": entry.get("level", "INFO"),
                    "module": entry.get("module", ""),
                }
                
                # If message is a dict with event structure, use it
                if isinstance(message, dict) and "event_type" in message:
                    event.update({
                        "event_type": message.get("event_type", "unknown"),
                        "event_category": message.get("event_category", "other"),
                        "session_id": message.get("session_id"),
                        "data": message.get("data", message),  # Use data field or entire message
                    })
                    events.append(event)
                # Otherwise skip non-event log lines
                
            except json.JSONDecodeError:
                # Just skip lines we can't parse - they're likely tracebacks or malformed
                continue
            except Exception as e:
                # Catch any other parsing errors and continue
                logger.debug(f"Error parsing line {line_num}: {e}")
                continue
    
    return events


def _extract_session_id(events: list[dict[str, Any]]) -> str:
    """Extract session ID from events."""
    for event in events:
        session_id = event.get("session_id")
        if session_id:
            return str(session_id)
    
    return "unknown"
