"""Format an agent session log into a readable summary."""

import json
import sys
from pathlib import Path
from datetime import datetime
from typing import Any


def parse_log_line(line: str) -> dict[str, Any] | None:
    """Parse a single log line."""
    line = line.strip()
    
    if not line or not line.startswith("{") or not line.endswith("}"):
        return None
    
    try:
        entry = json.loads(line)
        
        if not isinstance(entry, dict):
            return None
        
        # Parse message field if it's a JSON string
        message = entry.get("message")
        if isinstance(message, str):
            try:
                message = json.loads(message)
            except json.JSONDecodeError:
                return None
        
        # Only return events
        if isinstance(message, dict) and "event_type" in message:
            return {
                "timestamp": entry.get("time", ""),
                "level": entry.get("level", "INFO"),
                "module": entry.get("module", ""),
                "event_type": message.get("event_type"),
                "event_category": message.get("event_category"),
                "data": message.get("data", {}),
            }
        
        return None
        
    except (json.JSONDecodeError, Exception):
        return None


def format_event(idx: int, event: dict[str, Any]) -> str:
    """Format a single event in a readable way."""
    event_type = event["event_type"]
    category = event["event_category"]
    data = event["data"]
    timestamp = event["timestamp"]
    
    lines = [f"\n{'='*80}"]
    lines.append(f"Step {idx} | {timestamp} | {category.upper()}: {event_type}")
    lines.append(f"{'='*80}")
    
    if event_type == "user_message":
        lines.append(f"👤 USER: {data.get('content', '')}")
        
    elif event_type == "agent_step":
        step_type = data.get("step_type", "")
        if step_type == "planning":
            lines.append(f"🤔 AGENT PLANNING:")
            lines.append(f"   Context: {data.get('context_summary', '')}")
            lines.append(f"   Tools Available: {', '.join(data.get('available_tools', []))}")
        elif step_type == "decision":
            lines.append(f"🎯 AGENT DECISION:")
            lines.append(f"   Decision: {data.get('decision', '')}")
            lines.append(f"   Tools Planned: {data.get('tool_calls_planned', 0)}")
            preview = data.get("response_preview", "")
            if preview:
                lines.append(f"   Response: {preview[:200]}...")
                
    elif event_type == "agent_response":
        content = data.get("content", "")
        lines.append(f"🤖 AGENT RESPONSE:")
        if len(content) > 500:
            lines.append(f"   {content[:500]}...")
            lines.append(f"   ... (truncated, {len(content)} chars total)")
        else:
            lines.append(f"   {content}")
            
    elif event_type == "tool_call":
        tool_name = data.get("tool_name", "")
        tool_args = data.get("tool_args", {})
        lines.append(f"🔧 TOOL CALL: {tool_name}")
        lines.append(f"   Arguments:")
        for key, value in tool_args.items():
            if isinstance(value, str) and len(value) > 200:
                lines.append(f"      {key}: {value[:200]}... ({len(value)} chars)")
            else:
                lines.append(f"      {key}: {value}")
                
    elif event_type == "tool_result":
        tool_name = data.get("tool_name", "")
        success = data.get("success", False)
        result = data.get("result", {})
        lines.append(f"✅ TOOL RESULT: {tool_name}" if success else f"❌ TOOL ERROR: {tool_name}")
        
        if not success:
            lines.append(f"   Error: {result.get('error', 'Unknown error')}")
        else:
            if isinstance(result, dict):
                for key, value in result.items():
                    if isinstance(value, str) and len(value) > 200:
                        lines.append(f"   {key}: {value[:200]}... ({len(value)} chars)")
                    else:
                        lines.append(f"   {key}: {value}")
            else:
                result_str = str(result)
                if len(result_str) > 500:
                    lines.append(f"   {result_str[:500]}... ({len(result_str)} chars)")
                else:
                    lines.append(f"   {result_str}")
                    
    elif event_type == "artifact_snapshot":
        artifact_name = data.get("artifact_name", "")
        version = data.get("version", "")
        lines.append(f"📄 ARTIFACT SAVED: {artifact_name} (v{version})")
        content = data.get("content", "")
        if len(content) > 300:
            lines.append(f"   Content: {content[:300]}... ({len(content)} chars)")
        else:
            lines.append(f"   Content: {content}")
            
    elif event_type == "llm_request_with_tools_meta":
        model = data.get("model", "")
        input_tokens = data.get("input_tokens", 0)
        tools = data.get("tools_count", 0)
        lines.append(f"🧠 LLM REQUEST:")
        lines.append(f"   Model: {model}")
        lines.append(f"   Input Tokens: {input_tokens}")
        lines.append(f"   Tools Available: {tools}")
        
    elif event_type == "llm_response_with_tools_meta":
        model = data.get("model", "")
        output_tokens = data.get("output_tokens", 0)
        has_tool_calls = data.get("has_tool_calls", False)
        lines.append(f"🧠 LLM RESPONSE:")
        lines.append(f"   Model: {model}")
        lines.append(f"   Output Tokens: {output_tokens}")
        lines.append(f"   Tool Calls: {'Yes' if has_tool_calls else 'No'}")
        
    elif event_type == "tool_call_error" or event_type == "agent_error":
        error_type = data.get("error_type", "")
        error_msg = data.get("error_message", "")
        lines.append(f"❌ ERROR: {error_type}")
        lines.append(f"   Message: {error_msg}")
        if "recovery_attempted" in data:
            lines.append(f"   Recovery Attempted: {data['recovery_attempted']}")
            
    else:
        lines.append(f"   Data: {json.dumps(data, indent=2)[:500]}")
    
    return "\n".join(lines)


def format_session(log_file: Path) -> str:
    """Format entire session log."""
    events = []
    
    with log_file.open("r", encoding="utf-8") as f:
        for line in f:
            event = parse_log_line(line)
            if event:
                events.append(event)
    
    if not events:
        return "No events found in log file."
    
    # Sort by timestamp
    events.sort(key=lambda e: e["timestamp"])
    
    # Format header
    output = [
        "\n" + "="*80,
        f"AGENT SESSION SUMMARY",
        f"="*80,
        f"Log File: {log_file.name}",
        f"Total Events: {len(events)}",
        f"Start Time: {events[0]['timestamp']}",
        f"End Time: {events[-1]['timestamp']}",
        "="*80,
    ]
    
    # Format each event
    for idx, event in enumerate(events):
        output.append(format_event(idx, event))
    
    # Summary
    output.append(f"\n{'='*80}")
    output.append(f"SESSION COMPLETE - {len(events)} events processed")
    output.append(f"{'='*80}\n")
    
    return "\n".join(output)


def main():
    """Main entry point."""
    if len(sys.argv) > 1:
        log_file = Path(sys.argv[1])
    else:
        # Find latest log - assumes running from project root
        logs_dir = Path("logs")
        if not logs_dir.exists():
            # Try relative to this file
            logs_dir = Path(__file__).parent.parent.parent / "logs"
        
        log_files = sorted(logs_dir.glob("prompt_agent_*.log"), key=lambda p: p.stat().st_mtime)
        if not log_files:
            print("No log files found")
            sys.exit(1)
        log_file = log_files[-1]
    
    if not log_file.exists():
        print(f"Log file not found: {log_file}")
        sys.exit(1)
    
    print(format_session(log_file))


if __name__ == "__main__":
    main()
