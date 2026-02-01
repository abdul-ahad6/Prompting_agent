"""Sample prompts for testing."""

SAMPLE_PROMPT_SIMPLE = """
You are a helpful assistant.

Given a topic, write a brief summary.

Topic: {{topic}}
"""

SAMPLE_PROMPT_WITH_VARS = """
Generate content for {{platform}} about {{topic}} targeting {{audience}}.

Requirements:
- Keep it under {{max_words}} words
- Use a {{tone}} tone
"""

SAMPLE_PURPOSE_DESCRIPTION = """
Write engaging social media posts that:
1. Hook the reader in the first line
2. Provide value
3. Include a call to action
"""
