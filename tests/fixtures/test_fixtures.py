"""Test fixtures for Prompt Agent tests."""

import pytest
from prompt_agent.models.prompt import Variable


@pytest.fixture
def sample_variables():
    """Sample variables for testing."""
    return [
        Variable(
            name="topic",
            type="string",
            description="The topic",
            examples=["AI", "ML"],
            required=True,
        ),
        Variable(
            name="audience",
            type="string",
            description="Target audience",
            examples=["developers", "executives"],
            required=True,
        ),
    ]


@pytest.fixture
def sample_prompt_purpose():
    """Sample prompt purpose."""
    return "Generate engaging content for social media"
