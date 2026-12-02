"""Concrete LLM provider adapters."""

from __future__ import annotations

import json
from typing import Any

import httpx

from llm.base import LLMError, LLMMessage, LLMProvider, LLMResponse, LLMTimeoutError, ToolCall


class FakeLLMProvider(LLMProvider):
    """Deterministic fake for tests and local scaffold."""

    name = "fake"

    def __init__(self, *args: Any, scripted: list[LLMResponse] | None = None, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.scripted = list(scripted or [])
        self.calls: list[list[LLMMessage]] = []

    def _complete(self, messages: list[LLMMessage], **kwargs: Any) -> LLMResponse:
        self.calls.append(messages)
        if self.scripted:
            return self.scripted.pop(0)
        # Default: stop action for orchestrator
        return LLMResponse(
            content=json.dumps({"action": "stop", "args": {"reason": "fake_default"}}),
            tool_calls=[ToolCall(name="stop", arguments={"reason": "fake_default"})],
        )


class OpenAICompatibleProvider(LLMProvider):
    name = "openai_compatible"

    def _complete(self, messages: list[LLMMessage], **kwargs: Any) -> LLMResponse:
        if not self.api_base_url:
            raise LLMError("LLM_API_BASE_URL is required for openai_compatible provider")
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [m.model_dump() for m in messages],
        }
        if tools := kwargs.get("tools"):
            body["tools"] = [{"type": "function", "function": t} for t in tools]
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(f"{self.api_base_url}/chat/completions", headers=headers, json=body)
                resp.raise_for_status()
                data = resp.json()
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError("LLM request timed out") from exc
        except httpx.HTTPError as exc:
            raise LLMError(f"LLM HTTP error: {exc}") from exc

        choice = data["choices"][0]["message"]
        tool_calls: list[ToolCall] = []
        for tc in choice.get("tool_calls") or []:
            fn = tc.get("function", {})
            args_raw = fn.get("arguments") or "{}"
            try:
                args = json.loads(args_raw) if isinstance(args_raw, str) else args_raw
            except json.JSONDecodeError as exc:
                raise LLMError("Invalid tool call arguments JSON") from exc
            tool_calls.append(ToolCall(name=fn.get("name", ""), arguments=args))
        return LLMResponse(content=choice.get("content") or "", tool_calls=tool_calls, raw=data)


class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def _complete(self, messages: list[LLMMessage], **kwargs: Any) -> LLMResponse:
        base = self.api_base_url or "https://api.anthropic.com"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        system = ""
        converted = []
        for m in messages:
            if m.role == "system":
                system = m.content
            else:
                converted.append({"role": m.role, "content": m.content})
        body: dict[str, Any] = {"model": self.model, "max_tokens": 2048, "messages": converted}
        if system:
            body["system"] = system
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(f"{base}/v1/messages", headers=headers, json=body)
                resp.raise_for_status()
                data = resp.json()
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError("Anthropic request timed out") from exc
        except httpx.HTTPError as exc:
            raise LLMError(f"Anthropic HTTP error: {exc}") from exc
        text = "".join(part.get("text", "") for part in data.get("content", []) if part.get("type") == "text")
        return LLMResponse(content=text, raw=data)


class AzureOpenAIProvider(OpenAICompatibleProvider):
    name = "azure_openai"
