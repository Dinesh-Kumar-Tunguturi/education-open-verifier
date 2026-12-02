"""Provider-independent LLM interface."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel, Field, ValidationError


class LLMMessage(BaseModel):
    role: str
    content: str


class ToolCall(BaseModel):
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class LLMResponse(BaseModel):
    content: str = ""
    tool_calls: list[ToolCall] = Field(default_factory=list)
    raw: dict[str, Any] = Field(default_factory=dict)


class LLMError(Exception):
    pass


class LLMTimeoutError(LLMError):
    pass


class LLMProvider(ABC):
    name: str = "base"

    def __init__(self, *, model: str, api_base_url: str = "", api_key: str = "", timeout: float = 60.0, max_retries: int = 3):
        self.model = model
        self.api_base_url = api_base_url.rstrip("/") if api_base_url else ""
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries

    @abstractmethod
    def _complete(self, messages: list[LLMMessage], **kwargs: Any) -> LLMResponse:
        raise NotImplementedError

    def complete(self, messages: list[LLMMessage], **kwargs: Any) -> LLMResponse:
        return self._with_retry(lambda: self._complete(messages, **kwargs))

    def complete_structured(self, messages: list[LLMMessage], schema: type[BaseModel], **kwargs: Any) -> BaseModel:
        response = self.complete(messages, response_format="json", **kwargs)
        try:
            return schema.model_validate_json(response.content)
        except ValidationError as exc:
            raise LLMError(f"Structured output validation failed: {exc}") from exc

    def tool_call(self, messages: list[LLMMessage], tools_schema: list[dict[str, Any]], **kwargs: Any) -> list[ToolCall]:
        response = self.complete(messages, tools=tools_schema, **kwargs)
        validated: list[ToolCall] = []
        allowed = {t["name"] for t in tools_schema if "name" in t}
        for call in response.tool_calls:
            if call.name not in allowed:
                raise LLMError(f"Tool call not in schema: {call.name}")
            validated.append(call)
        return validated

    def _with_retry(self, fn):
        delay = 0.5
        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                return fn()
            except LLMTimeoutError:
                raise
            except LLMError as exc:
                last_exc = exc
                if attempt >= self.max_retries:
                    break
                time.sleep(delay)
                delay *= 2
        raise LLMError(str(last_exc) if last_exc else "LLM call failed")
