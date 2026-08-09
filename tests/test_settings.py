import os

from config.settings import get_settings


def test_defaults_to_mock_provider(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    settings = get_settings()
    assert settings.llm_provider == "mock"
    assert settings.max_tool_calls == 12


def test_reads_provider_override(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    settings = get_settings()
    assert settings.llm_provider == "anthropic"
