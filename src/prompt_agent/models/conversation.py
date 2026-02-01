"""Conversation session models."""

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class MessageRole(str, Enum):
    """Message role in conversation."""

    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class ConversationMessage(BaseModel):
    """A message in the conversation."""

    role: MessageRole
    content: str
    timestamp: datetime = Field(default_factory=datetime.now)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ConversationState(str, Enum):
    """Current state of the conversation."""

    GATHERING_REQUIREMENTS = "gathering_requirements"
    READY_TO_OPTIMIZE = "ready_to_optimize"
    OPTIMIZING = "optimizing"
    PRESENTING_RESULTS = "presenting_results"
    REFINING = "refining"
    COMPLETE = "complete"


class PromptRequirements(BaseModel):
    """Extracted requirements from conversation."""

    purpose: Optional[str] = None
    existing_prompt: Optional[str] = None
    variables: list[dict[str, Any]] = Field(default_factory=list)
    output_schema: Optional[dict[str, Any]] = None
    known_problems: list[str] = Field(default_factory=list)
    target_model: str = "anthropic/claude-sonnet-4.5"
    max_iterations: int = 5
    num_test_cases: Optional[int] = None  # If None, orchestrator decides intelligently
    custom_benchmarks: Optional[dict[str, Any]] = None
    examples: list[dict[str, Any]] = Field(default_factory=list)
    tone_preferences: Optional[str] = None
    length_preferences: Optional[str] = None
    additional_context: Optional[str] = None

    @property
    def is_ready_to_optimize(self) -> bool:
        """Check if we have enough info to start optimization."""
        has_source = bool(self.purpose or self.existing_prompt)
        # Variables are optional - we can extract them or work without them
        return has_source


class ConversationSession(BaseModel):
    """Manages a conversational prompt engineering session."""

    session_id: str
    messages: list[ConversationMessage] = Field(default_factory=list)
    requirements: PromptRequirements = Field(default_factory=PromptRequirements)
    state: ConversationState = ConversationState.GATHERING_REQUIREMENTS
    current_prompt: Optional[str] = None
    optimization_results: Optional[dict[str, Any]] = None
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

    def add_message(self, role: MessageRole, content: str, metadata: Optional[dict] = None) -> None:
        """Add a message to the conversation."""
        message = ConversationMessage(
            role=role,
            content=content,
            metadata=metadata or {},
        )
        self.messages.append(message)
        self.updated_at = datetime.now()

    def get_conversation_history(self, last_n: Optional[int] = None) -> list[dict[str, str]]:
        """Get conversation history in OpenAI format."""
        messages = self.messages[-last_n:] if last_n else self.messages
        return [{"role": msg.role.value, "content": msg.content} for msg in messages]

    def update_state(self, new_state: ConversationState) -> None:
        """Update conversation state."""
        self.state = new_state
        self.updated_at = datetime.now()
