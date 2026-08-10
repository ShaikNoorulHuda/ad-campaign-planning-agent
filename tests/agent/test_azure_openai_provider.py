import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import agent.providers.azure_openai as azure_provider
from agent.providers.azure_openai import AzureOpenAIProvider


def test_translates_text_only_response(monkeypatch):
    fake_client = MagicMock()
    fake_message = SimpleNamespace(content="Here is your proposal.", tool_calls=None)
    fake_client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=fake_message)]
    )
    monkeypatch.setattr(
        azure_provider, "AzureOpenAI",
        lambda api_key, azure_endpoint, api_version: fake_client,
    )

    provider = AzureOpenAIProvider(
        api_key="k", endpoint="https://example.openai.azure.com", deployment="gpt-4o", api_version="2024-06-01"
    )
    response = provider.chat(messages=[{"role": "user", "content": "hi"}], tools=[], system="be helpful")

    assert response.text == "Here is your proposal."
    assert response.tool_calls == []
    assert response.stop_reason == "end_turn"
    call_kwargs = fake_client.chat.completions.create.call_args.kwargs
    assert call_kwargs["messages"][0] == {"role": "system", "content": "be helpful"}


def test_translates_tool_call_response(monkeypatch):
    fake_client = MagicMock()
    fake_tool_call = SimpleNamespace(
        id="call_1",
        function=SimpleNamespace(name="check_inventory", arguments=json.dumps({"zone": "Zone X", "weeks": 4})),
    )
    fake_message = SimpleNamespace(content=None, tool_calls=[fake_tool_call])
    fake_client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=fake_message)]
    )
    monkeypatch.setattr(
        azure_provider, "AzureOpenAI",
        lambda api_key, azure_endpoint, api_version: fake_client,
    )

    provider = AzureOpenAIProvider(
        api_key="k", endpoint="https://example.openai.azure.com", deployment="gpt-4o", api_version="2024-06-01"
    )
    response = provider.chat(messages=[{"role": "user", "content": "hi"}], tools=[])

    assert response.stop_reason == "tool_use"
    assert response.tool_calls[0].name == "check_inventory"
    assert response.tool_calls[0].arguments == {"zone": "Zone X", "weeks": 4}
