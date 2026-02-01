# Conversational Prompt Engineering Mode

Prompt Agent now features an **interactive conversational mode** - a ChatGPT-like interface specifically designed for prompt engineering!

## Overview

The conversational agent provides:

- 💬 **Natural conversation flow** - Just describe what you need
- 🤔 **Smart clarifying questions** - Only when truly needed  
- 🧠 **Intelligent defaults** - Infers sensible settings from context
- 🎯 **Automatic structured output decisions** - Uses JSON schema when appropriate
- 📚 **Educational approach** - Explains concepts and best practices
- 🔄 **Session memory** - Remembers your conversation history
- ⚡ **Streaming responses** - See answers as they're generated

## Quick Start

### Web Interface (Recommended)

```bash
# Start the server
uv run promptagent serve

# Open http://127.0.0.1:8000 in your browser
```

The new chat interface is now the default! You'll see:
- **Welcome screen** with example prompts to get started
- **Real-time streaming** responses
- **Beautiful, modern UI** inspired by modern chat applications
- **Easy mode switching** between chat and form modes

### CLI Chat Mode

For terminal lovers:

```bash
# Start interactive chat
uv run promptagent chat

# Resume a previous session
uv run promptagent chat --session <session-id>
```

## How It Works

### Intelligent Conversation Flow

The agent adapts its approach based on your needs:

#### 1. **Discovery Phase**
Tell it what you want to accomplish:

```
You: I need to analyze customer reviews