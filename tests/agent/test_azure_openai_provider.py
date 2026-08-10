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
        azure_provider,
        "AzureOpenAI",
        lambda api_key, azure_endpoint, api_version: fake_client,
    )

    provider = AzureOpenAIProvider(
        api_key="k",
        endpoint="https://example.openai.azure.com",
        deployment="gpt-4o",
        api_version="2024-06-01",
    )
    response = provider.chat(
        messages=[{"role": "user", "content": "hi"}], tools=[], system="be helpful"
    )

    assert response.text == "Here is your proposal."
    assert response.tool_calls == []
    assert response.stop_reason == "end_turn"
    call_kwargs = fake_client.chat.completions.create.call_args.kwargs
    assert call_kwargs["messages"][0] == {"role": "system", "content": "be helpful"}


def test_translates_tool_call_response(monkeypatch):
    fake_client = MagicMock()
    fake_tool_call = SimpleNamespace(
        id="call_1",
        function=SimpleNamespace(
            name="check_inventory", arguments=json.dumps({"zone": "Zone X", "weeks": 4})
        ),
    )
    fake_message = SimpleNamespace(content=None, tool_calls=[fake_tool_call])
    fake_client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=fake_message)]
    )
    monkeypatch.setattr(
        azure_provider,
        "AzureOpenAI",
        lambda api_key, azure_endpoint, api_version: fake_client,
    )

    provider = AzureOpenAIProvider(
        api_key="k",
        endpoint="https://example.openai.azure.com",
        deployment="gpt-4o",
        api_version="2024-06-01",
    )
    response = provider.chat(messages=[{"role": "user", "content": "hi"}], tools=[])

    assert response.stop_reason == "tool_use"
    assert response.tool_calls[0].name == "check_inventory"
    assert response.tool_calls[0].arguments == {"zone": "Zone X", "weeks": 4}


def test_translates_multiturn_conversation_with_tool_result(monkeypatch):
    fake_client = MagicMock()
    fake_message = SimpleNamespace(content="Here is your proposal.", tool_calls=None)
    fake_client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=fake_message)]
    )
    monkeypatch.setattr(
        azure_provider,
        "AzureOpenAI",
        lambda api_key, azure_endpoint, api_version: fake_client,
    )

    provider = AzureOpenAIProvider(
        api_key="k",
        endpoint="https://example.openai.azure.com",
        deployment="gpt-4o",
        api_version="2024-06-01",
    )
    messages = [
        {"role": "user", "content": "plan a campaign"},
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call_1",
                    "name": "check_inventory",
                    "arguments": {"zone": "Zone X", "weeks": 4},
                }
            ],
        },
        {
            "role": "tool",
            "tool_call_id": "call_1",
            "name": "check_inventory",
            "content": '{"slots": []}',
        },
    ]
    response = provider.chat(messages=messages, tools=[], system="be helpful")

    assert response.text == "Here is your proposal."
    assert response.stop_reason == "end_turn"

    # Verify the translated message format sent to Azure OpenAI API
    sent_messages = fake_client.chat.completions.create.call_args.kwargs["messages"]
    assert len(sent_messages) == 4

    # First message: system message (prepended)
    assert sent_messages[0]["role"] == "system"
    assert sent_messages[0]["content"] == "be helpful"

    # Second message: user message passthrough
    assert sent_messages[1]["role"] == "user"
    assert sent_messages[1]["content"] == "plan a campaign"

    # Third message: assistant with tool_calls (OpenAI function calling format)
    assert sent_messages[2]["role"] == "assistant"
    assert sent_messages[2]["content"] is None
    assert isinstance(sent_messages[2]["tool_calls"], list)
    assert len(sent_messages[2]["tool_calls"]) == 1
    assert sent_messages[2]["tool_calls"][0]["id"] == "call_1"
    assert sent_messages[2]["tool_calls"][0]["type"] == "function"
    assert sent_messages[2]["tool_calls"][0]["function"]["name"] == "check_inventory"
    assert sent_messages[2]["tool_calls"][0]["function"]["arguments"] == json.dumps(
        {"zone": "Zone X", "weeks": 4}
    )

    # Fourth message: tool result (OpenAI tool role format)
    assert sent_messages[3]["role"] == "tool"
    assert sent_messages[3]["tool_call_id"] == "call_1"
    assert sent_messages[3]["content"] == '{"slots": []}'
