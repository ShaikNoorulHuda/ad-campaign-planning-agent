import pytest

from agent.providers.anthropic import AnthropicProvider
from agent.providers.azure_openai import AzureOpenAIProvider
from agent.providers.factory import build_provider
from agent.providers.mock import MockProvider
from agent.providers.ollama import OllamaProvider
from config.settings import Settings


def test_defaults_to_mock():
    settings = Settings(llm_provider="mock")
    assert isinstance(build_provider(settings), MockProvider)


def test_builds_anthropic_when_configured():
    settings = Settings(
        llm_provider="anthropic", anthropic_api_key="test-key", anthropic_model="claude-sonnet-5"
    )
    assert isinstance(build_provider(settings), AnthropicProvider)


def test_builds_azure_openai_when_configured():
    settings = Settings(
        llm_provider="azure_openai",
        azure_openai_api_key="k",
        azure_openai_endpoint="https://x.openai.azure.com",
        azure_openai_deployment="gpt-4o",
        azure_openai_api_version="2024-06-01",
    )
    assert isinstance(build_provider(settings), AzureOpenAIProvider)


def test_builds_ollama_when_configured():
    settings = Settings(
        llm_provider="ollama",
        ollama_base_url="http://localhost:11434/v1",
        ollama_model="qwen2.5:7b",
    )
    assert isinstance(build_provider(settings), OllamaProvider)


def test_ollama_uses_defaults_with_no_extra_config():
    # Unlike anthropic/azure_openai, ollama needs no key -- defaults alone
    # (local Ollama on its standard port) are enough to construct.
    settings = Settings(llm_provider="ollama")
    assert isinstance(build_provider(settings), OllamaProvider)


def test_raises_on_unknown_provider():
    settings = Settings(llm_provider="not-a-real-provider")
    with pytest.raises(ValueError):
        build_provider(settings)


def test_raises_when_anthropic_selected_without_key():
    settings = Settings(llm_provider="anthropic", anthropic_api_key=None)
    with pytest.raises(ValueError):
        build_provider(settings)
