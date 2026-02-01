"""API routes for web interface."""

import json
import uuid
from typing import AsyncGenerator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from prompt_agent.agent_system import AgentSystem
from prompt_agent.llm.client import OpenRouterClient
from prompt_agent.storage import ArtifactStore

router = APIRouter(prefix="/api", tags=["api"])

_agent: AgentSystem | None = None
_artifact_store = ArtifactStore()


def get_agent() -> AgentSystem:
    """Get or create the Agent system singleton."""
    global _agent
    if _agent is None:
        _agent = AgentSystem()
    return _agent


class ChatMessage(BaseModel):
    """Chat message request."""

    message: str
    session_id: str | None = None


@router.post("/chat")
async def chat(request: ChatMessage):
    """Stream chat responses with SSE."""

    # Get Agent (lazy initialization)
    agent = get_agent()

    # Get or create session ID
    session_id = request.session_id or str(uuid.uuid4())
    _artifact_store.create_session(session_id)

    async def generate_chat_stream() -> AsyncGenerator[str, None]:
        """Generate SSE stream for chat."""
        try:
            # Send session ID first
            yield f"event: session\ndata: {json.dumps({'session_id': session_id})}\n\n"

            # Stream response chunks
            async for chunk in agent.chat(session_id, request.message):
                yield f"event: message\ndata: {json.dumps({'content': chunk})}\n\n"

            # Send done event
            yield f"event: done\ndata: {json.dumps({'complete': True})}\n\n"

        except Exception as e:
            import traceback
            error_details = traceback.format_exc()
            print(f"Chat error: {error_details}")  # Log to console
            yield f"event: error\ndata: {json.dumps({'error': str(e), 'type': type(e).__name__})}\n\n"

    return StreamingResponse(
        generate_chat_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/chat/session/{session_id}")
async def get_session(session_id: str):
    """Get conversation session history."""
    summary = _artifact_store.get_summary(session_id)
    return {"session_id": session_id, "summary": summary}


@router.delete("/chat/session/{session_id}")
async def delete_session(session_id: str):
    """Delete a conversation session."""
    return {"success": True}


@router.get("/models")
async def get_models():
    """Get list of available models."""
    async with OpenRouterClient() as client:
        models = await client.get_available_models()

    return {"models": models}
