"""Quantitative metrics calculator - programmatically derives metrics from logs."""

from datetime import datetime
from typing import Any

from evals_system.eval.models import QuantitativeMetrics


def calculate_quantitative_metrics(indexed_events: list[dict[str, Any]]) -> QuantitativeMetrics:
    """Calculate quantitative metrics from session log events.
    
    Args:
        indexed_events: List of log events with step_index added
        
    Returns:
        QuantitativeMetrics with calculated values
    """
    # Initialize counters
    conversation_turns = 0
    output_tokens = []
    tool_output_tokens = []
    tool_call_count = 0
    tool_errors = 0
    unique_tools = set()
    artifact_count = 0
    
    # Time tracking
    first_user_input_time = None
    last_event_time = None
    
    # Process events
    for event in indexed_events:
        event_type = event.get("event_type", "")
        data = event.get("data", {})
        timestamp_str = event.get("timestamp")
        
        # Parse timestamp if available
        if timestamp_str:
            try:
                event_time = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
                if last_event_time is None or event_time > last_event_time:
                    last_event_time = event_time
            except (ValueError, AttributeError):
                pass
        
        # Count conversation turns (user inputs)
        if event_type == "user_message":
            conversation_turns += 1
            if first_user_input_time is None and timestamp_str:
                try:
                    first_user_input_time = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
                except (ValueError, AttributeError):
                    pass
        
        # Track agent response tokens
        elif event_type == "agent_response":
            # Try to extract token counts if available
            if "tokens" in data:
                tokens = data["tokens"]
                if isinstance(tokens, dict) and "completion_tokens" in tokens:
                    output_tokens.append(tokens["completion_tokens"])
            # Estimate from response length as fallback
            elif "response" in data:
                # Rough estimate: 1 token ≈ 4 characters
                response = str(data["response"])
                estimated_tokens = len(response) / 4
                output_tokens.append(estimated_tokens)
        
        # Track tool calls
        elif event_type in ("tool_call", "tool_call_executing"):
            tool_call_count += 1
            tool_name = data.get("tool_name", "")
            if tool_name:
                unique_tools.add(tool_name)
        
        # Track tool errors
        elif event_type == "tool_call_error":
            tool_errors += 1
        
        # Track tool result tokens
        elif event_type == "tool_result":
            # Try to extract tool output size
            result = data.get("result", "")
            if isinstance(result, str):
                # Rough estimate: 1 token ≈ 4 characters
                estimated_tokens = len(result) / 4
                tool_output_tokens.append(estimated_tokens)
            elif isinstance(result, dict):
                # Estimate from JSON size
                import json
                result_str = json.dumps(result)
                estimated_tokens = len(result_str) / 4
                tool_output_tokens.append(estimated_tokens)
        
        # Count artifacts
        elif event_type == "artifact_snapshot":
            artifact_count += 1
    
    # Calculate averages
    avg_output_tokens_per_turn = (
        sum(output_tokens) / len(output_tokens) if output_tokens else 0.0
    )
    avg_tool_output_tokens = (
        sum(tool_output_tokens) / len(tool_output_tokens) if tool_output_tokens else 0.0
    )
    
    # Calculate time to completion
    time_to_completion_seconds = 0.0
    if first_user_input_time and last_event_time:
        time_diff = last_event_time - first_user_input_time
        time_to_completion_seconds = time_diff.total_seconds()
    
    return QuantitativeMetrics(
        conversation_turns=conversation_turns,
        avg_output_tokens_per_turn=round(avg_output_tokens_per_turn, 1),
        avg_tool_output_tokens=round(avg_tool_output_tokens, 1),
        tool_call_count=tool_call_count,
        time_to_completion_seconds=round(time_to_completion_seconds, 2),
        total_steps=len(indexed_events),
        tool_errors=tool_errors,
        unique_tools_used=len(unique_tools),
        artifact_count=artifact_count,
    )
