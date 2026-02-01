"""OpenRouter API client wrapper with retry logic and rate limiting."""

import asyncio
import logging
import time
from typing import Any, AsyncIterator, Optional

import httpx
from openai import AsyncOpenAI, OpenAI
from openai.types.chat import ChatCompletion, ChatCompletionChunk

from prompt_agent.config import settings
from prompt_agent.logging_config import log_event

logger = logging.getLogger("prompt_agent.llm.client")


class RateLimiter:
    """Simple rate limiter for API calls."""

    def __init__(self, max_per_minute: int):
        self.max_per_minute = max_per_minute
        self.calls: list[float] = []

    async def acquire(self) -> None:
        """Wait if necessary to respect rate limit."""
        now = time.time()
        # Remove calls older than 1 minute
        self.calls = [call_time for call_time in self.calls if now - call_time < 60]

        if len(self.calls) >= self.max_per_minute:
            # Wait until oldest call is more than 1 minute old
            sleep_time = 60 - (now - self.calls[0]) + 0.1
            if sleep_time > 0:
                await asyncio.sleep(sleep_time)
            # Recurse to try again
            await self.acquire()
        else:
            self.calls.append(now)


class OpenRouterClient:
    """Wrapper for OpenRouter API with retry logic and rate limiting."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        max_retries: Optional[int] = None,
        retry_delay: Optional[float] = None,
        rate_limit_per_minute: Optional[int] = None,
        timeout: Optional[int] = None,
    ):
        """Initialize OpenRouter client.

        Args:
            api_key: OpenRouter API key (defaults to settings)
            base_url: OpenRouter base URL (defaults to settings)
            max_retries: Maximum retry attempts (defaults to settings)
            retry_delay: Initial retry delay in seconds (defaults to settings)
            rate_limit_per_minute: Max calls per minute (defaults to settings)
            timeout: Request timeout in seconds (defaults to settings)
        """
        self.api_key = api_key or settings.openrouter_api_key
        self.base_url = base_url or settings.openrouter_base_url
        self.max_retries = max_retries or settings.max_retries
        self.retry_delay = retry_delay or settings.retry_delay
        self.timeout = timeout or settings.request_timeout

        self.rate_limiter = RateLimiter(
            rate_limit_per_minute or settings.rate_limit_per_minute
        )

        # Initialize sync and async clients
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
            timeout=self.timeout,
            max_retries=0,  # We handle retries ourselves
        )
        self.async_client = AsyncOpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
            timeout=self.timeout,
            max_retries=0,  # We handle retries ourselves
        )

    async def _retry_with_backoff(
        self,
        func: Any,
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        """Execute function with exponential backoff retry logic.

        Args:
            func: Async function to execute
            *args: Positional arguments for func
            **kwargs: Keyword arguments for func

        Returns:
            Result from func

        Raises:
            Exception: Last exception if all retries exhausted
        """
        last_exception = None
        delay = self.retry_delay

        for attempt in range(self.max_retries):
            try:
                # Apply rate limiting
                await self.rate_limiter.acquire()
                # Execute function
                return await func(*args, **kwargs)
            except (httpx.TimeoutException, httpx.ConnectError) as e:
                last_exception = e
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(delay)
                    delay *= 2  # Exponential backoff
            except Exception as e:
                # Don't retry on other exceptions (e.g., invalid input)
                raise e

        # All retries exhausted
        if last_exception:
            raise last_exception
        raise RuntimeError("Retry logic failed unexpectedly")

    async def create_chat_completion(
        self,
        model: str,
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        stream: bool = False,
        session_id: Optional[str] = None,
        suppress_detailed_logging: bool = False,
        **kwargs: Any,
    ) -> ChatCompletion | AsyncIterator[ChatCompletionChunk]:
        """Create a chat completion with retry logic.

        Args:
            model: Model identifier
            messages: List of message dicts with 'role' and 'content'
            temperature: Sampling temperature (0-2)
            max_tokens: Maximum tokens to generate
            stream: Whether to stream the response
            session_id: Optional session ID for logging context
            suppress_detailed_logging: If True, skip DEBUG level logging (for bulk operations)
            **kwargs: Additional parameters for the API

        Returns:
            ChatCompletion or async iterator of ChatCompletionChunk if streaming
        """

        async def _create() -> ChatCompletion | AsyncIterator[ChatCompletionChunk]:
            # Only log detailed request at DEBUG level if not suppressed
            if not suppress_detailed_logging:
                log_event(
                    logger,
                    "llm_request_full",
                    level=logging.DEBUG,
                    session_id=session_id,
                    model=model,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    stream=stream,
                    messages=messages,
                )
            if messages:
                last_msg = messages[-1]
                content_preview = str(last_msg.get("content", ""))[:200]
                log_event(
                    logger,
                    "llm_request_preview",
                    level=logging.INFO,
                    session_id=session_id,
                    event_category="llm",
                    model=model,
                    last_message_preview=content_preview,
                )
            
            result = await self.async_client.chat.completions.create(
                model=model,
                messages=messages,  # type: ignore
                temperature=temperature,
                max_tokens=max_tokens,
                stream=stream,
                **kwargs,
            )
            if not stream and hasattr(result, 'usage'):
                tokens = self.get_token_usage(result)
            
            # Only log detailed response if not suppressed
            if not suppress_detailed_logging:
                log_event(
                    logger,
                    "llm_response_full",
                    level=logging.DEBUG,
                    session_id=session_id,
                    model=model,
                    tokens=tokens,
                    content=result.choices[0].message.content if result.choices else "",
                )
                log_event(
                    logger,
                    "llm_response_meta",
                    level=logging.INFO,
                    session_id=session_id,
                    event_category="llm",
                    model=model,
                    tokens=tokens,
                )
            return result

        return await self._retry_with_backoff(_create)
    
    def get_token_usage(self, response: ChatCompletion) -> dict[str, int]:
        """Extract token usage from response.
        
        Args:
            response: ChatCompletion response
            
        Returns:
            Dict with 'prompt_tokens', 'completion_tokens', 'total_tokens'
        """
        if hasattr(response, 'usage') and response.usage:
            return {
                'prompt_tokens': response.usage.prompt_tokens or 0,
                'completion_tokens': response.usage.completion_tokens or 0,
                'total_tokens': response.usage.total_tokens or 0,
            }
        return {
            'prompt_tokens': 0,
            'completion_tokens': 0,
            'total_tokens': 0,
        }

    async def create_chat_completion_with_tools(
        self,
        model: str,
        messages: list[dict[str, str]],
        tools: list[dict[str, Any]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        tool_choice: str = "auto",
        session_id: Optional[str] = None,
        **kwargs: Any,
    ) -> ChatCompletion:
        """Create a chat completion with tool calling.

        Args:
            model: Model identifier
            messages: List of message dicts with 'role' and 'content'
            tools: List of tool definitions
            temperature: Sampling temperature (0-2)
            max_tokens: Maximum tokens to generate
            tool_choice: Tool choice strategy ('auto', 'none', or specific tool)
            **kwargs: Additional parameters for the API

        Returns:
            ChatCompletion with potential tool calls
        """

        async def _create() -> ChatCompletion:
            log_event(
                logger,
                "llm_request_with_tools_full",
                level=logging.DEBUG,
                session_id=session_id,
                model=model,
                tool_count=len(tools),
                tool_choice=tool_choice,
                temperature=temperature,
                max_tokens=max_tokens,
                messages=messages,
            )
            log_event(
                logger,
                "llm_request_with_tools_meta",
                level=logging.INFO,
                session_id=session_id,
                event_category="llm",
                model=model,
                tool_count=len(tools),
            )
            
            result = await self.async_client.chat.completions.create(
                model=model,
                messages=messages,  # type: ignore
                tools=tools,  # type: ignore
                tool_choice=tool_choice,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs,
            )
            if hasattr(result, 'usage'):
                tokens = self.get_token_usage(result)
                log_event(
                    logger,
                    "llm_response_with_tools_full",
                    level=logging.DEBUG,
                    session_id=session_id,
                    model=model,
                    tokens=tokens,
                    content=result.choices[0].message.content if result.choices else "",
                )
                log_event(
                    logger,
                    "llm_response_with_tools_meta",
                    level=logging.INFO,
                    session_id=session_id,
                    event_category="llm",
                    model=model,
                    tokens=tokens,
                )
            if hasattr(result.choices[0].message, 'tool_calls') and result.choices[0].message.tool_calls:
                tool_names = [tc.function.name for tc in result.choices[0].message.tool_calls]
                log_event(
                    logger,
                    "llm_tool_calls",
                    level=logging.INFO,
                    session_id=session_id,
                    event_category="llm",
                    model=model,
                    tools=tool_names,
                )
            return result

        return await self._retry_with_backoff(_create)

    async def get_available_models(self) -> list[dict[str, str]]:
        """Get list of available models from OpenRouter.

        Returns:
            List of model info dicts with 'id', 'name', 'provider'
        """
        try:
            # OpenRouter doesn't have a direct models endpoint in OpenAI SDK
            # We'll return a curated list of common models
            return [
                {
                    "id": "anthropic/claude-sonnet-4.5",
                    "name": "Claude Sonnet 4.5",
                    "provider": "Anthropic",
                },
                {
                    "id": "anthropic/claude-3.5-sonnet",
                    "name": "Claude 3.5 Sonnet",
                    "provider": "Anthropic",
                },
                {
                    "id": "openai/gpt-4-turbo",
                    "name": "GPT-4 Turbo",
                    "provider": "OpenAI",
                },
                {
                    "id": "openai/gpt-4o",
                    "name": "GPT-4o",
                    "provider": "OpenAI",
                },
                {
                    "id": "google/gemini-pro-1.5",
                    "name": "Gemini Pro 1.5",
                    "provider": "Google",
                },
                {
                    "id": "meta-llama/llama-3.1-70b-instruct",
                    "name": "Llama 3.1 70B",
                    "provider": "Meta",
                },
            ]
        except Exception:
            # Return empty list on error
            return []

    async def close(self) -> None:
        """Close the client connections."""
        await self.async_client.close()
        self.client.close()

    async def stream_chat(
        self,
        messages: list[dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        system_prompt: Optional[str] = None,
    ) -> AsyncIterator[str]:
        """Stream chat completion responses.
        
        Args:
            messages: List of chat messages
            model: Model to use (defaults to agent model)
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            system_prompt: System prompt to prepend
            
        Yields:
            Content chunks as they arrive
        """
        model = model or settings.agent_model

        # Add system prompt if provided
        if system_prompt:
            messages = [{"role": "system", "content": system_prompt}] + messages

        async def _stream() -> AsyncIterator[str]:
            stream = await self.async_client.chat.completions.create(
                model=model,
                messages=messages,  # type: ignore
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
            )
            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content

        # Apply rate limiting
        await self.rate_limiter.acquire()

        # Stream with retry
        try:
            async for content in _stream():
                yield content
        except Exception as e:
            # On error, retry if retries remaining
            for attempt in range(self.max_retries):
                try:
                    await asyncio.sleep(self.retry_delay * (2**attempt))
                    async for content in _stream():
                        yield content
                    return
                except Exception:
                    if attempt == self.max_retries - 1:
                        raise e

    async def __aenter__(self) -> "OpenRouterClient":
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Async context manager exit."""
        await self.close()
