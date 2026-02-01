# Agent Evaluation System

This directory contains the complete evaluation framework for the prompt-agent system.

## Structure

```
evals_system/
├── eval/
│   ├── __init__.py           # Main exports
│   ├── models.py             # Pydantic models for all evaluations
│   ├── orchestrator.py       # Main evaluation orchestrator
│   ├── log_evaluator.py      # Log file parser and evaluator
│   ├── quantitative.py       # Programmatic metrics calculator
│   ├── format_session.py     # Human-readable session formatter
│   ├── run_latest.py         # CLI script to evaluate latest log
│   ├── eval_specific.py      # Evaluate specific log file
│   └── evaluators/
│       ├── efficiency.py         # Efficiency evaluator
│       ├── goal_achievement.py   # Goal achievement evaluator
│       ├── tool_correctness.py   # Tool correctness evaluator
│       └── failure_points.py     # Failure points evaluator
```

## Usage

### Evaluate Latest Agent Session

```bash
# From project root
python -m evals_system.eval.run_latest

# Or with uv
uv run python -m evals_system.eval.run_latest
```

### Evaluate Specific Log File

```bash
python -m evals_system.eval.eval_specific logs/prompt_agent_20260119_174415.log
```

### Format Session for Reading

```bash
# Output to terminal
python evals_system/eval/format_session.py

# Save to file
python evals_system/eval/format_session.py > session_summary.txt

# Specific log file
python evals_system/eval/format_session.py logs/prompt_agent_20260119_174415.log
```

## Output

Evaluations are saved to `evals/` directory with the format:
```
evals/eval_{session_id}_{log_filename}.json
```

Each evaluation includes:
- **Overall scores** (efficiency, goal achievement, tool correctness)
- **Quantitative metrics** (turns, tokens, time, errors)
- **4 detailed evaluator outputs**:
  - Efficiency analysis with redundancy patterns
  - Goal achievement with intent analysis
  - Tool correctness with usage analysis
  - Failure points with recovery tracking

## Evaluation Pillars

### 1. Efficiency (0-10)
Measures workflow efficiency, redundancy, and optimal path adherence.

### 2. Goal Achievement (0-10)
Evaluates if the final output satisfies user intent and requirements.

### 3. Tool Correctness (0-10)
Assesses tool selection, parameter correctness, and output interpretation.

### 4. Failure Points
Identifies critical failures, recovery attempts, and downstream effects.

## Architecture

The system uses:
- **LLM-as-a-Judge**: 4 parallel evaluators with structured outputs
- **Programmatic Metrics**: Deterministic calculations from logs
- **Step Indexing**: 0-based chronological event numbering
- **AgentRunEvent Schema**: Standardized log format

See `eval/models.py` for complete schemas and `eval/orchestrator.py` for evaluation flow.
