# Prompting Agent

An AI agent that helps you create, test, and iterate on LLM prompts. It saves prompts as versioned artifacts, generates test samples, runs evaluations, and provides detailed performance analysis.

## What It Does

The agent assists with prompt engineering through a conversation:
1. **Creates prompts** based on your requirements
2. **Generates test samples** to validate the prompt
3. **Runs evaluations** to check prompt performance
4. **Saves artifacts** (prompts, samples, evaluation criteria)
5. **Provides feedback** on what's working and what needs improvement

All sessions are logged and can be evaluated to measure agent performance.

## Quick Start

### Installation

```bash
# Clone and install
git clone https://github.com/abdul-ahad6/prompting_agent.git
cd prompt-agent

# Install with uv (recommended)
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync
```

### Setup

```bash
# Copy environment file
cp .env.example .env

# Add your OpenRouter API key to .env
OPENROUTER_API_KEY=your_key_here
```

### Run the Agent

```bash
# Start the agent chat interface
uv run promptagent serve

# Open http://127.0.0.1:8000 in your browser
```

## Example Session

```
You: Create a prompt to classify Instagram DM messages as partnership, spam, or other

Agent: [Creates classification prompt with categories and instructions]
       [Generates 15 test messages in multiple languages]
       [Runs prompt on all samples and shows results]
       
You: Generate more edge cases

Agent: [Creates 30 additional samples including edge cases]
       [Validates prompt performance across all 45 samples]
```

**Session scored 8.8/10 (Grade A)** when evaluated.

## Core Features

### 🗂️ Artifact Management
- **Prompts**: Versioned, timestamped saves
- **Samples**: Generated test inputs for validation
- **Evaluations**: Custom criteria and test results
- **Runs**: Complete execution history

### 🧪 Testing
- **Auto-generation**: Creates diverse test cases
- **Multi-language**: Handles edge cases and stress tests
- **Batch execution**: Runs prompts on all samples
- **Result tracking**: Saves outputs for analysis

### 📊 Evaluation System

The agent tracks everything it does in structured logs. You can evaluate any session to see:

```bash
# Evaluate the latest agent session
uv run python -m evals_system.eval.run_latest
```

**Evaluation Output:**
```json
{
  "overall_score": 8.8,
  "overall_grade": "A",
  "scores": {
    "efficiency_score": 7,          // Workflow optimization
    "goal_achievement_score": 10,   // Met requirements
    "tool_correctness_score": 9,    // Tool usage quality
    "has_critical_failures": false
  },
  "quantitative_metrics": {
    "conversation_turns": 3,
    "tool_call_count": 9,
    "time_to_completion_seconds": 234,
    "tool_errors": 1
  }
}
```

### 📖 Session Formatting

Get a human-readable summary of any session:

```bash
# Format latest session
uv run python evals_system/eval/format_session.py > session.txt

# View specific log
uv run python evals_system/eval/format_session.py logs/prompt_agent_20260119.log
```

**Output includes:**
- All user messages
- Agent planning and decisions
- Tool calls with arguments
- Tool results and artifacts
- LLM requests and responses
- Errors and recovery attempts

## How It Works

### Architecture

```
┌─────────────────┐
│  User Request   │
└────────┬────────┘
         │
    ┌────▼────────────┐
    │  Agent System   │  ← Claude Sonnet 4.5
    │  (agent_system) │
    └────┬────────────┘
         │
         ├─────────────────────┬─────────────────────┬─────────────────────┐
         │                     │                     │                     │
    ┌────▼────────────┐  ┌────▼────────────┐  ┌────▼────────────┐  ┌────▼────────────┐
    │  save_prompt    │  │ generate_samples│  │  run_prompt     │  │ create_eval_    │
    │                 │  │                 │  │                 │  │   criteria      │
    └─────────────────┘  └─────────────────┘  └─────────────────┘  └─────────────────┘
              │                    │                    │                    │
         ┌────▼────────────────────▼────────────────────▼────────────────────▼────┐
         │                     Artifacts (data/)                                   │
         │  • Prompts (versioned)  • Samples  • Evals  • Runs                      │
         └──────────────────────────────────────────────────────────────────────────┘
```

### Tools Available

| Tool | Purpose | Example |
|------|---------|---------|
| `save_prompt` | Store prompt with version | Save classifier v1 |
| `generate_samples` | Create test inputs | Generate 20 Instagram DMs |
| `run_prompt_latest` | Execute on samples | Classify all messages |
| `create_eval_criteria` | Define success metrics | "95% accuracy required" |
| `run_eval_latest` | Score results | Check accuracy |
| `get_artifact_summary` | View history | Show all prompt versions |

### Logging

Every action is logged to `logs/prompt_agent_YYYYMMDD_HHMMSS.log`:

```json
{
  "event_type": "tool_call",
  "event_category": "tool",
  "session_id": "abc-123",
  "data": {
    "tool_name": "generate_samples",
    "tool_args": {"instruction": "...", "n": 15}
  }
}
```

**Event Types:**
- `user_message` - User input
- `agent_step` - Agent planning/decisions
- `tool_call` / `tool_result` - Tool execution
- `llm_request` / `llm_response` - LLM API calls
- `artifact_snapshot` - Saved artifacts

## Evaluation System

Located in `evals_system/` - separate from core agent code.

### 4 Evaluation Pillars

1. **Efficiency (0-10)**
   - Redundancy patterns
   - Optimal path adherence
   - Tool call efficiency

2. **Goal Achievement (0-10)**
   - User intent satisfaction
   - Requirement completeness
   - Artifact quality

3. **Tool Correctness (0-10)**
   - Tool selection appropriateness
   - Parameter correctness
   - Output interpretation

4. **Failure Points**
   - Critical failures (session-breaking)
   - Recoverable failures
   - Recovery success rate

### Programmatic Metrics

Automatically calculated from logs:
- Conversation turns
- Token usage (total and per turn)
- Tool call count and errors
- Time to completion
- Unique tools used
- Artifact versions

## Project Structure

```
prompt-agent/
├── src/prompt_agent/        # Core agent system
│   ├── agent_system.py      # Main agent loop (LangGraph)
│   ├── agent_tools.py       # Tool implementations
│   ├── llm/                 # OpenRouter client
│   └── logging_config.py    # Structured logging
│
├── evals_system/            # Evaluation framework
│   └── eval/
│       ├── models.py        # Pydantic schemas
│       ├── orchestrator.py  # Evaluation orchestrator
│       ├── evaluators/      # 4 LLM evaluators
│       ├── quantitative.py  # Programmatic metrics
│       └── format_session.py# Session formatter
│
├── logs/                    # Session logs (ignored)
├── evals/                   # Evaluation results (ignored)
├── data/                    # Agent artifacts (ignored)
└── .env                     # API keys (ignored)
```

## Configuration

### Environment Variables

```bash
# Required
OPENROUTER_API_KEY=your_key

# Optional (defaults shown)
AGENT_MODEL=anthropic/claude-sonnet-4.5        # Main agent
TOOL_MODEL=google/gemini-3-flash-preview       # Tools & samples
DEFAULT_RUN_MODEL=anthropic/claude-sonnet-4.5  # Prompt execution
LOG_LEVEL=INFO                                 # DEBUG, INFO, WARNING
LOG_FORMAT=json                                # json or text
```

### Agent Behavior

The agent automatically:
- Tracks conversation context across turns
- Saves artifacts with version numbers
- Generates diverse test samples (15-30 typical)
- Handles errors and retries failed operations
- Provides detailed feedback on prompt performance

## Development

### Running Tests

```bash
uv sync --dev
uv run pytest
uv run pytest --cov=prompt_agent
```

### Type Checking

```bash
uv run mypy src/
```

### Linting

```bash
uv run ruff check src/
uv run ruff check --fix src/
```

## Common Workflows

### 1. Create and Test a Prompt

```bash
# Start agent
uv run promptagent serve

# In browser:
# "Create a prompt to [your task]"
# "Generate test samples"
# "Run the prompt on all samples"
# "Show me the results"
```

### 2. Evaluate Agent Performance

```bash
# After session completes
uv run python -m evals_system.eval.run_latest

# Review scores and feedback
cat evals/eval_*.json | jq '.overall_assessment'
```

### 3. Debug Issues

```bash
# Format session for review
uv run python evals_system/eval/format_session.py > debug.txt

# Check for errors
grep -A 5 "ERROR" debug.txt

# View tool failures
grep "tool_call_error" logs/prompt_agent_*.log
```

### 4. Iterate on Prompts

```bash
# Get latest prompt version
# In chat: "Show me the current prompt"

# Make manual edits
# In chat: "Save this improved version: [paste prompt]"

# Test updated version
# In chat: "Run this on the existing samples"
```

## Troubleshooting

**Agent not responding?**
- Check `.env` has valid `OPENROUTER_API_KEY`
- Verify network connection
- Check logs for API errors

**Low evaluation scores?**
- Review session log for errors
- Check if agent missed key requirements
- Look for tool call failures

**Missing artifacts?**
- Check `data/` directory exists
- Verify write permissions
- Look for error logs

**Evaluation fails?**
- Ensure log file exists in `logs/`
- Check log format is valid JSON
- Try formatting session first to debug

## Contributing

1. Fork the repository
2. Create a feature branch
3. Add tests for new features
4. Run linting and tests
5. Submit a pull request

## License

MIT License - see LICENSE file for details

## FAQ

### How do I get an OpenRouter API key?
Visit [https://openrouter.ai/keys](https://openrouter.ai/keys) and sign in with your GitHub or Google account. Copy your API key and add it to your `.env` file as `OPENROUTER_API_KEY`.

### Can I use other LLM providers?
Yes! The agent is designed to be modular. You can configure different models in your `.env` file using the `AGENT_MODEL`, `TOOL_MODEL`, and `DEFAULT_RUN_MODEL` variables. See the Configuration section above for details.

### How do I reset or clear all artifacts and logs?
Simply delete the contents of the `data/`, `logs/`, and `evals/` directories. These are ignored by git and safe to remove for a fresh start.

### Where can I get help or report issues?
If you encounter problems, first check the Troubleshooting section above. For bugs or feature requests, open an issue on the [GitHub repository](https://github.com/abdul-ahad6/prompting_agent/issues).

## Community & Support

- **GitHub Issues:** [Report bugs or request features](https://github.com/abdul-ahad6/prompting_agent/issues)
- **Discussions:** [Join the conversation](https://github.com/abdul-ahad6/prompting_agent/discussions)
- **Contributing:** See the Contributing section above for guidelines.

---
