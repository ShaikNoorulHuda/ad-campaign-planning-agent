"""Single switch point for provider choice. api/main.py calls only
build_provider — never imports a concrete provider class directly."""

from agent.providers.anthropic import AnthropicProvider
from agent.providers.azure_openai import AzureOpenAIProvider
from agent.providers.base import LLMProvider
from agent.providers.mock import MockProvider
from agent.providers.ollama import OllamaProvider
from config.settings import Settings


def build_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "mock":
        return MockProvider()

    if settings.llm_provider == "anthropic":
        if not settings.anthropic_api_key:
            raise ValueError("llm_provider=anthropic requires ANTHROPIC_API_KEY to be set")
        return AnthropicProvider(api_key=settings.anthropic_api_key, model=settings.anthropic_model)

    if settings.llm_provider == "azure_openai":
        missing = [
            name
            for name, value in [
                ("AZURE_OPENAI_API_KEY", settings.azure_openai_api_key),
                ("AZURE_OPENAI_ENDPOINT", settings.azure_openai_endpoint),
                ("AZURE_OPENAI_DEPLOYMENT", settings.azure_openai_deployment),
            ]
            if not value
        ]
        if missing:
            raise ValueError(f"llm_provider=azure_openai requires: {', '.join(missing)}")
        return AzureOpenAIProvider(
            api_key=settings.azure_openai_api_key,
            endpoint=settings.azure_openai_endpoint,
            deployment=settings.azure_openai_deployment,
            api_version=settings.azure_openai_api_version,
        )

    if settings.llm_provider == "ollama":
        if not settings.ollama_base_url or not settings.ollama_model:
            raise ValueError("llm_provider=ollama requires OLLAMA_BASE_URL and OLLAMA_MODEL")
        return OllamaProvider(base_url=settings.ollama_base_url, model=settings.ollama_model)

    raise ValueError(f"unknown llm_provider: {settings.llm_provider!r}")
