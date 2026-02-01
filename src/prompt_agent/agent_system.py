"""LangGraph-based agent system for prompt optimization."""

import json
import logging
from typing import Annotated, Any, AsyncGenerator, Literal, Sequence, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages

from prompt_agent import agent_tools
from prompt_agent.config import settings
from prompt_agent.logging_config import log_event, setup_logging
from prompt_agent.storage import ArtifactStore

logger = logging.getLogger("prompt_agent.agent.system")


class AgentState(TypedDict):
    """State for the agent graph."""

    messages: Annotated[list, add_messages]
    session_id: str


def _create_session_aware_tools(session_id: str) -> list[BaseTool]:
    """Create tool instances that use the session_id from state.
    
    This wraps each tool function to inject the session_id automatically.
    """
    from functools import wraps
    from langchain_core.tools import StructuredTool
    
    tools = []
    
    # save_prompt
    async def _save_prompt(content: str, notes: str = "") -> str:
        result = await agent_tools.save_prompt.ainvoke(
            {"content": content, "notes": notes, "session_id": session_id}
        )
        return f"Saved prompt version {result['prompt_version']} for session {session_id}"
    
    tools.append(
        StructuredTool.from_function(
            func=_save_prompt,
            coroutine=_save_prompt,
            name="save_prompt",
            description="Save a prompt to the session. Use this to persist prompts you create or modify.",
        )
    )
    
    # generate_samples
    async def _generate_samples(instruction: str, n: int) -> str:
        result = await agent_tools.generate_samples.ainvoke(
            {"instruction": instruction, "n": n, "session_id": session_id}
        )
        return f"Generated {len(result['samples'])} samples (version {result['sample_version']})"
    
    tools.append(
        StructuredTool.from_function(
            func=_generate_samples,
            coroutine=_generate_samples,
            name="generate_samples",
            description="Generate n test input samples based on an instruction.",
        )
    )
    
    # run_prompt_latest
    async def _run_prompt_latest(model: str = None, concurrency: int = 10) -> str:
        result = await agent_tools.run_prompt_latest.ainvoke(
            {"model": model, "concurrency": concurrency, "session_id": session_id}
        )
        if result.get("success"):
            return f"Run completed: {result['run_id']} with {len(result['outputs'])} outputs"
        return f"Run failed: {result.get('error', 'Unknown error')}"
    
    tools.append(
        StructuredTool.from_function(
            func=_run_prompt_latest,
            coroutine=_run_prompt_latest,
            name="run_prompt_latest",
            description="Run the latest prompt with latest samples in parallel.",
        )
    )
    
    # create_eval_criteria
    async def _create_eval_criteria(instruction: str) -> str:
        result = await agent_tools.create_eval_criteria.ainvoke(
            {"instruction": instruction, "session_id": session_id}
        )
        criteria = result["criteria"]
        return f"Created eval criteria with rubric: {json.dumps(criteria.get('scoring_rubric', {}))}"
    
    tools.append(
        StructuredTool.from_function(
            func=_create_eval_criteria,
            coroutine=_create_eval_criteria,
            name="create_eval_criteria",
            description="Create evaluation criteria based on an instruction.",
        )
    )
    
    # run_eval_latest
    async def _run_eval_latest() -> str:
        result = await agent_tools.run_eval_latest.ainvoke({"session_id": session_id})
        if result.get("success"):
            evals = result.get("evaluations", [])
            if evals:
                return f"Evaluated {len(evals)} run(s)"
            return result.get("message", "No pending runs")
        return f"Eval failed: {result.get('error', 'Unknown error')}"
    
    tools.append(
        StructuredTool.from_function(
            func=_run_eval_latest,
            coroutine=_run_eval_latest,
            name="run_eval_latest",
            description="Run evaluations on pending (unevaluated) runs using stored criteria.",
        )
    )
    
    # get_artifact_summary
    async def _get_artifact_summary() -> str:
        result = await agent_tools.get_artifact_summary.ainvoke({"session_id": session_id})
        return json.dumps(result, indent=2)
    
    tools.append(
        StructuredTool.from_function(
            func=_get_artifact_summary,
            coroutine=_get_artifact_summary,
            name="get_artifact_summary",
            description="Get a summary of all artifacts in the current session (prompts, samples, runs, evals).",
        )
    )
    
    # get_latest_prompt
    async def _get_latest_prompt() -> str:
        result = await agent_tools.get_latest_prompt.ainvoke({"session_id": session_id})
        prompt = result.get("prompt")
        if prompt:
            return f"Latest prompt (v{prompt['_version']}): {prompt['content'][:200]}..."
        return "No prompt saved yet"
    
    tools.append(
        StructuredTool.from_function(
            func=_get_latest_prompt,
            coroutine=_get_latest_prompt,
            name="get_latest_prompt",
            description="Get the latest prompt content from the session.",
        )
    )
    
    return tools


def create_agent_system() -> tuple[StateGraph, MemorySaver]:
    """Create the LangGraph agent system with tools and checkpointer.

    Returns:
        Tuple of (compiled graph, checkpointer)
    """
    setup_logging()
    logger.info("Initializing LangGraph agent system")

    # Use MemorySaver for now - simpler and no async context manager issues
    # Sessions will be persisted in memory during server lifetime
    checkpointer = MemorySaver()
    
    # Initialize artifact store
    artifact_store = ArtifactStore()

    # Create LLM - using OpenRouter via OpenAI-compatible API
    llm = ChatOpenAI(
        model=settings.agent_model,
        api_key=settings.openrouter_api_key,
        base_url=settings.openrouter_base_url,
        temperature=0.7,
    )

    # Define agent node
    async def agent_node(state: AgentState) -> dict:
        """Main agent decision node."""
        session_id = state["session_id"]
        messages = state["messages"]

        # Create session-aware tools for this specific session
        session_tools = _create_session_aware_tools(session_id)
        llm_with_tools = llm.bind_tools(session_tools)

        # Get artifact summary for context
        summary = artifact_store.get_summary(session_id)
        
        # Log agent planning step
        log_event(
            logger,
            "agent_step",
            level=logging.INFO,
            session_id=session_id,
            event_category="agent",
            step_type="planning",
            reasoning="Analyzing current session state and preparing to process request",
            context_summary=summary,
            available_tools=[tool.name for tool in session_tools],
        )
        
        # Build system message with context
        system_content = (
            "You are a prompt engineering assistant. Your goal is to help users "
            "create, test, and optimize prompts through an iterative workflow.\n\n"
            "## Available Tools\n"
            "- save_prompt: Save/update the prompt you're working on\n"
            "- generate_samples: Create test input samples\n"
            "- run_prompt_latest: Run the prompt with samples\n"
            "- create_eval_criteria: Define evaluation criteria\n"
            "- run_eval_latest: Evaluate outputs based on criteria\n"
            "- get_artifact_summary: Check current session state\n"
            "- get_latest_prompt: Retrieve the current prompt\n\n"
            "## Workflow\n"
            "1. Understand user's goal\n"
            "2. Create/refine the prompt and save it\n"
            "3. Generate test samples\n"
            "4. Run the prompt with samples\n"
            "5. Define evaluation criteria\n"
            "6. Evaluate results\n"
            "7. Iterate based on results\n\n"
            f"## Current Session State\n{json.dumps(summary, indent=2)}\n\n"
            "Be proactive: if the user asks to create a prompt, immediately use save_prompt. "
            "If they want to test it, generate samples and run it. Always communicate what you're doing."
        )

        # Check if we need to inject/update system message
        if not messages or not isinstance(messages[0], SystemMessage):
            messages = [SystemMessage(content=system_content)] + messages
        else:
            # Update system message with latest context
            messages[0] = SystemMessage(content=system_content)

        logger.debug(f"Agent node invoked for session {session_id}")
        response = await llm_with_tools.ainvoke(messages)

        # Log agent decision based on response
        has_tool_calls = bool(response.tool_calls) if hasattr(response, "tool_calls") else False
        log_event(
            logger,
            "agent_step",
            level=logging.INFO,
            session_id=session_id,
            event_category="agent",
            step_type="decision",
            decision="tool_execution" if has_tool_calls else "direct_response",
            tool_calls_planned=[tc["name"] for tc in response.tool_calls] if has_tool_calls else [],
            response_preview=str(response.content)[:200] if hasattr(response, "content") else "",
        )

        log_event(
            logger,
            "agent_response",
            session_id=session_id,
            event_category="agent",
            response=response.content if hasattr(response, "content") else str(response),
            has_tool_calls=has_tool_calls,
        )

        return {"messages": [response]}

    # Custom tool node that handles tool calls with session context
    async def tool_node(state: AgentState) -> dict:
        """Execute tool calls."""
        session_id = state["session_id"]
        messages = state["messages"]
        last_message = messages[-1]

        if not hasattr(last_message, "tool_calls") or not last_message.tool_calls:
            return {"messages": []}

        # Create session-aware tools
        session_tools = _create_session_aware_tools(session_id)
        tool_map = {tool.name: tool for tool in session_tools}

        tool_messages = []
        for tool_call in last_message.tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call["args"]
            tool_call_id = tool_call["id"]

            log_event(
                logger,
                "tool_call_executing",
                session_id=session_id,
                event_category="tool",
                tool_name=tool_name,
                tool_args=tool_args,
                tool_call_id=tool_call_id,
            )

            if tool_name in tool_map:
                try:
                    tool = tool_map[tool_name]
                    result = await tool.ainvoke(tool_args)
                    tool_messages.append(
                        ToolMessage(
                            content=str(result),
                            tool_call_id=tool_call_id,
                            name=tool_name,
                        )
                    )
                    log_event(
                        logger,
                        "tool_call_success",
                        session_id=session_id,
                        event_category="tool",
                        tool_name=tool_name,
                        result=result,
                    )
                except Exception as e:
                    logger.error(f"Tool {tool_name} failed: {e}", exc_info=True)
                    
                    # Log error with context
                    log_event(
                        logger,
                        "tool_call_error",
                        session_id=session_id,
                        event_category="tool",
                        tool_name=tool_name,
                        tool_args=tool_args,
                        error_type=type(e).__name__,
                        error_message=str(e),
                        recovery_possible=not isinstance(e, (ValueError, KeyError)),
                    )
                    
                    tool_messages.append(
                        ToolMessage(
                            content=f"Error: {str(e)}",
                            tool_call_id=tool_call_id,
                            name=tool_name,
                        )
                    )
            else:
                tool_messages.append(
                    ToolMessage(
                        content=f"Error: Tool '{tool_name}' not found",
                        tool_call_id=tool_call_id,
                        name=tool_name,
                    )
                )

        return {"messages": tool_messages}

    # Define router to determine next step
    def should_continue(state: AgentState) -> Literal["tools", "__end__"]:
        """Determine if we should use tools or end."""
        last_message = state["messages"][-1]
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            return "tools"
        return "__end__"

    # Create graph
    workflow = StateGraph(AgentState)

    # Add nodes
    workflow.add_node("agent", agent_node)
    workflow.add_node("tools", tool_node)

    # Add edges
    workflow.set_entry_point("agent")
    workflow.add_conditional_edges("agent", should_continue)
    workflow.add_edge("tools", "agent")

    # Compile
    graph = workflow.compile(checkpointer=checkpointer)

    logger.info("LangGraph agent system initialized successfully")
    return graph, checkpointer


class AgentSystem:
    """Manages the LangGraph agent and provides chat interface."""

    def __init__(self):
        """Initialize the agent system."""
        self._graph = None
        self._checkpointer = None
        self._initialized = False

    async def _ensure_initialized(self):
        """Lazy initialization of the graph."""
        if not self._initialized:
            self._graph, self._checkpointer = create_agent_system()
            self._initialized = True

    async def chat(self, session_id: str, message: str) -> AsyncGenerator[str, None]:
        """Send a message to the agent and stream the response.

        Args:
            session_id: Unique session identifier
            message: User's message

        Yields:
            Response chunks as they're generated
        """
        await self._ensure_initialized()

        # Log user message
        log_event(
            logger,
            "user_message",
            session_id=session_id,
            event_category="user",
            message=message,
            message_length=len(message),
        )

        # Create state
        state = {
            "messages": [HumanMessage(content=message)],
            "session_id": session_id,
        }

        # Configuration for checkpointing
        config = {"configurable": {"thread_id": session_id}}

        try:
            # Stream the agent's response
            async for event in self._graph.astream(state, config, stream_mode="values"):
                if "messages" in event:
                    last_message = event["messages"][-1]

                    # Stream AI responses
                    if isinstance(last_message, AIMessage) and last_message.content:
                        content = last_message.content
                        for char in content:
                            yield char

                    # Handle tool results
                    elif isinstance(last_message, ToolMessage):
                        log_event(
                            logger,
                            "tool_result_received",
                            session_id=session_id,
                            event_category="tool",
                            tool_call_id=last_message.tool_call_id,
                        )

        except Exception as e:
            logger.error(f"Error in chat for session {session_id}: {e}", exc_info=True)
            error_msg = f"Error: {str(e)}"
            
            # Log error with recovery attempt
            log_event(
                logger,
                "agent_error",
                session_id=session_id,
                event_category="agent",
                error_type=type(e).__name__,
                error_message=str(e),
                recovery_attempted=True,
                recovery_strategy="returning_error_message_to_user",
            )
            
            for char in error_msg:
                yield char

    async def close(self):
        """Clean up resources."""
        # MemorySaver doesn't need explicit cleanup
        self._checkpointer = None
        self._graph = None
        self._initialized = False
