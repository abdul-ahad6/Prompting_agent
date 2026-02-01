# Configuration Guide

Complete guide to configuring Prompt Agent.

## Configuration Methods

### 1. Command Line Arguments

Most flexible for quick tasks:

```bash
promptagent create \
  --purpose "Your prompt purpose" \
  --variables "var1:type1,var2:type2" \
  --model anthropic/claude-sonnet-4.5 \
  --max-iterations 5 \
  --output result.xml
```

### 2. JSON Config File

Best for reproducible runs:

```json
{
  "purpose": "...",
  "variables": [...],
  "run_model": "...",
  "max_iterations": 5
}
```

Run with: `promptagent create --config myconfig.json`

### 3. Environment Variables

Set defaults in `.env`:

```bash
OPENROUTER_API_KEY=required
AGENT_MODEL=anthropic/claude-sonnet-4.5
TOOL_MODEL=google/gemini-3-flash-preview
DEFAULT_RUN_MODEL=anthropic/claude-sonnet-4.5
MAX_ITERATIONS=5
```

## Configuration Options

### Required

#### `purpose` OR `prompt`
- `purpose`: Description for generating new prompts
- `prompt`: Existing prompt text to improve
- Exactly one must be provided

#### `variables`
Array of variable definitions:

```json
{
  "name": "variable_name",
  "type": "string",
  "description": "What this variable represents",
  "examples": ["example1", "example2"],
  "required": true
}
```

**Supported types**: string, int, float, list, object, text, boolean

#### `run_model`
OpenRouter model identifier:
- `anthropic/claude-sonnet-4.5`
- `anthropic/claude-3.5-sonnet`
- `openai/gpt-4-turbo`
- `openai/gpt-4o`
- `google/gemini-pro-1.5`

### Optional

#### `samples`
User-provided test data:

```json
"samples": [
  {
    "variable_name": "value",
    "another_var": "another value"
  }
]
```

#### `benchmarks`
Custom evaluation criteria:

```json
"benchmarks": {
  "max_words": 100,
  "must_include_cta": true,
  "tone": "professional yet approachable",
  "custom_criteria": [
    "Criterion 1",
    "Criterion 2"
  ]
}
```

#### `max_iterations`
- Default: `5`
- Range: `1-20`
- Higher = more optimization, but slower

#### `output_file`
- Path to save final prompt
- If not provided, outputs to stdout

## Advanced Configuration

### Convergence Settings

In `.env`:

```bash
# Stop if improvement < 3% for 2 iterations
CONVERGENCE_THRESHOLD=0.03
```

### Rate Limiting

```bash
# Max API calls per minute
RATE_LIMIT_PER_MINUTE=60

# Retry settings
MAX_RETRIES=3
RETRY_DELAY=1.0
```

### Timeouts

```bash
# Request timeout in seconds
REQUEST_TIMEOUT=120
```

## Example Configurations

### Minimal Config

```json
{
  "purpose": "Translate text to French",
  "variables": [
    {"name": "text", "type": "string", "description": "Text to translate"}
  ],
  "run_model": "anthropic/claude-sonnet-4"
}
```

### Full Config

```json
{
  "purpose": "Generate product descriptions",
  "variables": [
    {
      "name": "product",
      "type": "string",
      "description": "Product name",
      "examples": ["Laptop", "Phone"],
      "required": true
    },
    {
      "name": "features",
      "type": "list",
      "description": "Key features",
      "examples": ["fast processor", "long battery"],
      "required": true
    }
  ],
  "samples": [
    {
      "product": "UltraBook Pro",
      "features": ["lightweight", "16GB RAM", "all-day battery"]
    }
  ],
  "benchmarks": {
    "max_words": 100,
    "tone": "professional",
    "custom_criteria": [
      "Mentions at least 2 features",
      "Includes benefit statement"
    ]
  },
  "run_model": "anthropic/claude-sonnet-4.5",
  "max_iterations": 7,
  "output_file": "product_prompt.xml"
}
```

## Tips

- **Use samples** when you have specific data patterns
- **Set custom benchmarks** for domain-specific requirements
- **Increase iterations** for complex prompts
- **Start with 3-5 iterations** for most use cases
- **Use verbose mode** (`--verbose`) to see detailed progress
