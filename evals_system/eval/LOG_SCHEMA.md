# Log Schema for Evaluator

This document describes all structured events logged to `logs/prompt_agent_*.log` that the evaluator can parse.

## Event Types

### 1. Session Events

#### `session_created`
Logged when a new Parlant session is created.
```json
{
  "event_type": "session_created",
  "session_id": "abc123",
  "agent_id": "agent_xyz"
}
```

#### `user_message`
Logged when user sends a message to the agent.
```json
{
  "event_type": "user_message",
  "session_id": "abc123",
  "message": "full user message text",
  "message_length": 42
}
```

#### `agent_response`
Logged when agent responds to user.
```json
{
  "event_type": "agent_response",
  "session_id": "abc123",
  "response": "full agent response text",
  "response_length": 150
}
```

### 2. Tool Events

#### `tool_call_executing`
Logged when a tool is invoked (before execution).
```json
{
  "event_type": "tool_call_executing",
  "session_id": "abc123",
  "tool_name": "generate_samples",
  "tool_args": {
    "instruction": "full instruction text",
    "n": 20
  },
  "tool_call_id": "toolu_..."
}
```

#### `tool_call_success`
Logged after tool execution completes successfully.
```json
{
  "event_type": "tool_call_success",
  "session_id": "abc123",
  "tool_name": "save_prompt",
  "result": "Saved prompt version 1 for session abc123"
}
```

#### `tool_call_error`
Logged when a tool execution fails.
```json
{
  "event_type": "tool_call_error",
  "session_id": "abc123",
  "tool_name": "run_prompt_latest",
  "error": "Missing prompt or samples"
}
```

#### `tool_result`
Detailed tool result with metadata (logged at INFO level).
```json
{
  "event_type": "tool_result",
  "session_id": "abc123",
  "tool": "save_prompt",
  "prompt_version": 2,
  "content_preview": "You are a message classification system...",
  "content_length": 1234,
  "has_variables": true,
  "notes": "Instagram DM classifier"
}
```

#### `artifact_snapshot` ⭐ NEW
**Full structured artifact data for evaluator (logged at INFO level).**

This is the key event type that provides complete context to the evaluator.

**Prompt Snapshot:**
```json
{
  "event_type": "artifact_snapshot",
  "session_id": "abc123",
  "artifact_type": "prompt",
  "artifact_version": 1,
  "artifact_data": {
    "content": "You are a message classification system for Instagram DMs...",
    "notes": "Instagram DM classifier for spam vs partnership",
    "length": 1234
  }
}
```

**Samples Snapshot:**
```json
{
  "event_type": "artifact_snapshot",
  "session_id": "abc123",
  "artifact_type": "samples",
  "artifact_version": 1,
  "artifact_data": {
    "samples": [
      {
        "id": "sample_001",
        "inputs": {"message": "Hey! Want to collab?"},
        "description": "Partnership offer - casual",
        "category": "typical"
      }
      // ... all samples
    ],
    "count": 15,
    "instruction": "Generate 15 Instagram DM messages..."
  }
}
```

**Evaluation Criteria Snapshot:**
```json
{
  "event_type": "artifact_snapshot",
  "session_id": "abc123",
  "artifact_type": "eval_criteria",
  "artifact_data": {
    "scoring_rubric": {
      "classification_accuracy": 0.4,
      "logical_justification": 0.4,
      "formatting_adherence": 0.2
    },
    "evaluation_instructions": "Evaluate if the Instagram DM classification...",
    "key_concerns": ["Incorrect classification", "Weak justification"],
    "success_criteria": ["Correct category", "Logical reasoning"]
  }
}
```

**Prompt Run Snapshot:**
```json
{
  "event_type": "artifact_snapshot",
  "session_id": "abc123",
  "artifact_type": "prompt_run",
  "artifact_data": {
    "run_id": "79197ce9-af84-4b14-8a59-9ef72b0a3130",
    "prompt_version": 1,
    "sample_version": 1,
    "model": "anthropic/claude-sonnet-4.5",
    "outputs": [
      {
        "id": "sample_001",
        "inputs": {"message": "..."},
        "output": "Category: partnership\nJustification: ...",
        "category": "typical"
      }
      // ... all outputs
    ],
    "prompt_content": "You are a message classification system..."
  }
}
```

**Evaluation Results Snapshot:**
```json
{
  "event_type": "artifact_snapshot",
  "session_id": "abc123",
  "artifact_type": "evaluation_results",
  "artifact_data": {
    "evaluations": [
      {
        "run_id": "...",
        "prompt_version": 1,
        "sample_version": 1,
        "model": "anthropic/claude-sonnet-4.5",
        "results": [
          {
            "id": "sample_001",
            "score": 90,
            "issues": ["Minor formatting inconsistency"],
            "notes": "Correctly classified partnership..."
          },
          {
            "id": "sample_002",
            "score": 30,
            "issues": ["Incorrect classification", "Logical inconsistency"],
            "notes": "Failed to identify bot-like spam..."
          }
          // ... all evaluation results
        ]
      }
    ],
    "statistics": {
      "avg_score": 85.2,
      "min_score": 30,
      "max_score": 100,
      "total_outputs": 15,
      "failures": [
        {
          "id": "sample_002",
          "score": 30,
          "issues": ["..."],
          "notes": "..."
        }
      ]
    }
  }
}
```

#### `evaluation_result`
Individual sample evaluation (logged at INFO level).
```json
{
  "event_type": "evaluation_result",
  "session_id": "abc123",
  "output_id": "sample_001",
  "output_category": "typical",
  "score": 90,
  "issues": ["Minor formatting inconsistency"],
  "notes_preview": "Correctly classified partnership..."
}
```

#### `evaluation_error`
Evaluation parsing failure (logged at ERROR level).
```json
{
  "event_type": "evaluation_error",
  "session_id": "abc123",
  "output_id": "sample_002",
  "error": "JSON parse error",
  "raw_content": "..."
}
```

### 3. LLM Events

#### `llm_request_preview`
Preview of LLM request (logged at INFO level for context).
```json
{
  "event_type": "llm_request_preview",
  "session_id": "abc123",
  "model": "google/gemini-3-flash-preview",
  "last_message_preview": "Generate 15 diverse input samples..."
}
```

#### `llm_response_meta`
LLM response metadata (logged at INFO level).
```json
{
  "event_type": "llm_response_meta",
  "session_id": "abc123",
  "model": "google/gemini-3-flash-preview",
  "tokens": {
    "prompt_tokens": 287,
    "completion_tokens": 1246,
    "total_tokens": 1533
  }
}
```

#### `llm_request_full` (DEBUG only)
Full LLM request (logged at DEBUG level to file only, suppressed for bulk operations).
```json
{
  "event_type": "llm_request_full",
  "session_id": "abc123",
  "model": "google/gemini-3-flash-preview",
  "temperature": 0.7,
  "max_tokens": 2048,
  "messages": [
    {"role": "user", "content": "full message text"}
  ]
}
```

#### `llm_response_full` (DEBUG only)
Full LLM response (logged at DEBUG level to file only, suppressed for bulk operations).
```json
{
  "event_type": "llm_response_full",
  "session_id": "abc123",
  "model": "google/gemini-3-flash-preview",
  "tokens": 1234,
  "content": "full response content"
}
```

## Log File Format

Each line in the log file is a JSON object with this structure:

```json
{
  "time": "2026-01-15 18:30:45",
  "level": "DEBUG",
  "module": "prompt_agent.parlant.tools",
  "message": "{\"event_type\": \"tool_call\", ...}"
}
```

The `message` field contains the serialized event data.

## What the Evaluator Needs

The evaluator parses the log file and extracts:

1. **Session timeline**: Ordered list of all events for a session_id
2. **User intent**: First `user_message` event
3. **Agent actions**: All `tool_call_executing` events with parameters
4. **Tool results**: All `tool_call_success` events with summaries
5. **Artifact snapshots**: All `artifact_snapshot` events with full structured data
   - Prompts (full content)
   - Samples (complete lists)
   - Evaluation criteria (rubrics and instructions)
   - Prompt runs (all outputs)
   - Evaluation results (individual scores and failures)
6. **LLM reasoning**: Request previews and token usage
7. **Final output**: Last `agent_response` event

### Key Insight: Artifact Snapshots

The `artifact_snapshot` events are **the primary source of truth** for the evaluator. They contain:

- **Complete data** (not summaries or previews)
- **Structured format** (easy to parse and analyze)
- **All context** needed to judge the agent's performance

Without artifact snapshots, the evaluator would need to:
- Query the database for artifacts
- Reconstruct state from partial logs
- Make judgments without full context

With artifact snapshots, the evaluator:
- ✅ Has everything in the log file
- ✅ Can evaluate offline (no DB access needed)
- ✅ Sees exactly what the agent saw
- ✅ Can identify specific failure patterns

## Parsing Example

```python
import json

events = []
with open("logs/prompt_agent_20260115_183000.log") as f:
    for line in f:
        log_entry = json.loads(line)
        event_data = json.loads(log_entry["message"])
        events.append({
            "timestamp": log_entry["time"],
            "level": log_entry["level"],
            "module": log_entry["module"],
            **event_data
        })

# Filter by session
session_events = [e for e in events if e.get("session_id") == "abc123"]
```
