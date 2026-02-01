"""Basic test suite for Prompt Agent."""

import pytest
from prompt_agent.models.prompt import Variable, TestCase


def test_variable_model():
    """Test Variable model creation."""
    var = Variable(
        name="test_var",
        type="string",
        description="Test variable",
        examples=["ex1", "ex2"],
        required=True,
    )
    assert var.name == "test_var"
    assert var.type == "string"
    assert len(var.examples) == 2


def test_test_case_model():
    """Test TestCase model creation."""
    tc = TestCase(
        id="test_1",
        inputs={"var1": "value1"},
        description="Test case 1",
        category="typical",
    )
    assert tc.id == "test_1"
    assert tc.category == "typical"
    assert tc.inputs["var1"] == "value1"


@pytest.mark.asyncio
async def test_placeholder():
    """Placeholder test for async testing."""
    # Add actual tests with mocked LLM responses
    pass
