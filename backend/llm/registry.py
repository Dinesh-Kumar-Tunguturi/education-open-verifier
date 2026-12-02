"""LLM provider registry — discovery must not couple to a single vendor."""

from __future__ import annotations

from django.conf import settings

from llm.adapters import AnthropicProvider, AzureOpenAIProvider, FakeLLMProvider, OpenAICompatibleProvider
from llm.base import LLMProvider

PROVIDERS: dict[str, type[LLMProvider]] = {
    "fake": FakeLLMProvider,
    "openai_compatible": OpenAICompatibleProvider,
    "openai": OpenAICompatibleProvider,
    "anthropic": AnthropicProvider,
    "azure_openai": AzureOpenAIProvider,
}


def get_llm_provider(
    provider: str | None = None,
    *,
    model: str | None = None,
    api_base_url: str | None = None,
    api_key: str | None = None,
) -> LLMProvider:
    name = (provider or settings.LLM_PROVIDER or "fake").lower()
    cls = PROVIDERS.get(name)
    if cls is None:
        raise ValueError(f"Unknown LLM provider: {name}")
    return cls(
        model=model or settings.LLM_MODEL,
        api_base_url=api_base_url if api_base_url is not None else settings.LLM_API_BASE_URL,
        api_key=api_key if api_key is not None else settings.LLM_API_KEY,
        timeout=float(settings.LLM_TIMEOUT_SECONDS),
        max_retries=int(settings.LLM_MAX_RETRIES),
    )
