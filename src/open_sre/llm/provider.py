"""LiteLLM-based LLM provider implementation."""

from typing import Any

import litellm
from litellm import acompletion
from litellm.exceptions import APIError, AuthenticationError, RateLimitError

from open_sre.config.settings import settings
from open_sre.llm.protocols import (
    LLMProvider,
    LLMRequest,
    LLMResponse,
    Message,
    ToolDefinition,
)


class LLMError(Exception):
    """Raised when an LLM operation fails."""

    def __init__(self, message: str, cause: Exception | None = None) -> None:
        self.cause = cause
        super().__init__(message)


class LiteLLMProvider(LLMProvider):
    """LLM provider using LiteLLM for model abstraction.

    Supports OpenAI, Anthropic, and other providers via LiteLLM.
    """

    def __init__(
        self,
        api_base: str | None = None,
        api_key: str | None = None,
        default_model: str | None = None,
    ) -> None:
        """Initialize the LiteLLM provider.

        Args:
            api_base: Base URL for the API. Defaults to settings.
            api_key: API key for authentication. Defaults to settings.
            default_model: Default model to use. Defaults to settings.
        """
        self._api_base = api_base or settings.llm_api_base
        self._api_key = api_key or settings.llm_api_key
        self._default_model = default_model or settings.default_model

        # Configure litellm
        if self._api_key:
            litellm.api_key = self._api_key

    async def complete(self, request: LLMRequest) -> LLMResponse:
        """Send a completion request to the LLM.

        Args:
            request: The LLM request containing messages and options.

        Returns:
            LLMResponse: The completion response.

        Raises:
            LLMError: If the completion fails.
        """
        model = request.model or self._default_model
        messages = self._convert_messages(request.messages)

        kwargs: dict[str, Any] = {
            "model": model,
            "messages": messages,
        }

        if request.tools:
            kwargs["tools"] = self._convert_tools(request.tools)

        if request.temperature is not None:
            kwargs["temperature"] = request.temperature

        if request.max_tokens is not None:
            kwargs["max_tokens"] = request.max_tokens

        try:
            response = await acompletion(**kwargs)
            return self._parse_response(response)
        except AuthenticationError as e:
            raise LLMError(f"Authentication failed: {e}", cause=e) from e
        except RateLimitError as e:
            raise LLMError(f"Rate limit exceeded: {e}", cause=e) from e
        except APIError as e:
            raise LLMError(f"API error: {e}", cause=e) from e
        except Exception as e:
            raise LLMError(f"Unexpected error during completion: {e}", cause=e) from e

    def _convert_messages(self, messages: list[Message]) -> list[dict[str, Any]]:
        """Convert internal Message objects to LiteLLM format.

        Args:
            messages: List of internal Message objects.

        Returns:
            list[dict]: Messages in LiteLLM format.
        """
        result = []
        for msg in messages:
            converted: dict[str, Any] = {
                "role": msg.role,
                "content": msg.content,
            }
            if msg.name:
                converted["name"] = msg.name
            if msg.tool_calls:
                converted["tool_calls"] = msg.tool_calls
            if msg.tool_call_id:
                converted["tool_call_id"] = msg.tool_call_id
            result.append(converted)
        return result

    def _convert_tools(self, tools: list[ToolDefinition]) -> list[dict[str, Any]]:
        """Convert internal ToolDefinition objects to LiteLLM format.

        Args:
            tools: List of internal ToolDefinition objects.

        Returns:
            list[dict]: Tools in LiteLLM/OpenAI function calling format.
        """
        result = []
        for tool in tools:
            result.append({
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                },
            })
        return result

    def _parse_response(self, response: Any) -> LLMResponse:
        """Parse LiteLLM response into internal LLMResponse format.

        Args:
            response: Raw response from LiteLLM.

        Returns:
            LLMResponse: Parsed response.
        """
        choice = response.choices[0]
        message = choice.message

        # Extract tool calls if present
        tool_calls = None
        if hasattr(message, "tool_calls") and message.tool_calls:
            tool_calls = [
                {
                    "id": tc.id,
                    "type": tc.type,
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in message.tool_calls
            ]

        return LLMResponse(
            content=message.content or "",
            tool_calls=tool_calls,
            finish_reason=choice.finish_reason,
            usage={
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            },
        )
