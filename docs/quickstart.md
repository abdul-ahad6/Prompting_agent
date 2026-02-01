# Quickstart Guide

Get started with Prompt Agent in 5 minutes!

## Installation

```bash
# Option 1: Using uv (recommended)
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync

# Option 2: Using pip
pip install -e .
```

## Setup API Key

1. Get your OpenRouter API key from [openrouter.ai](https://openrouter.ai)

2. Create `.env` file:

```bash
cp .env.example .env
```

3. Add your key:

```bash
OPENROUTER_API_KEY=your_key_here
```

## Your First Optimization

### Command Line

```bash
uv run promptagent create \
  --purpose "Write engaging social media posts" \
  --variables "topic:string,platform:string" \
  --model anthropic/claude-sonnet-4.5 \
  --output my_prompt.xml
```

### Using JSON Config

1. Create `my_config.json`:

```json
{
  "purpose": "Write engaging social media posts",
  "variables": [
    {
      "name": "topic",
      "type": "string",
      "description": "Post topic",
      "examples": ["AI", "sustainability"]
    },
    {
      "name": "platform",
      "type": "string",
      "description": "Social platform",
      "examples": ["Twitter", "LinkedIn"]
    }
  ],
  "run_model": "anthropic/claude-sonnet-4.5",
  "max_iterations": 5
}
```

2. Run:

```bash
uv run promptagent create --config my_config.json
```

### Web Interface

```bash
uv run promptagent serve
```

Open http://127.0.0.1:8000 and use the web form!

## Understanding Results

The system will:
1. Extract variables (if needed)
2. Generate test inputs
3. Run baseline evaluation
4. Optimize over 5 iterations
5. Show final score and improvement

Example output:

```
Baseline score: 65/100
...iterations...
Final score: 87/100
Improvement: +22 points
```

## Next Steps

- Check out [examples/](../examples/) for more configurations
- Read the [Configuration Guide](configuration.md)
- Learn about [Evaluation Criteria](evaluation.md)
- Explore [XML Best Practices](xml_best_practices.md)
