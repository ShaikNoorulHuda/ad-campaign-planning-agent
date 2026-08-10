import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import agent.providers.ollama as ollama_provider
from agent.providers.ollama import OllamaProvider


def test_translates_text_only_response(monkeypatch):
    fake_client = MagicMock()
    fake_message = SimpleNamespace(content="Here is your proposal.", tool_calls=None)
    fake_client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=fake_message)]
    )
    monkeypatch.setattr(
        ollama_provider,
        "OpenAI",
        lambda base_url, api_key: fake_client,
    )

    provider = OllamaProvider(base_url="http://localhost:11434/v1", model="qwen2.5:7b")
    response = provider.chat(
        messages=[{"role": "user", "content": "hi"}], tools=[], system="be helpful"
    )

    assert response.text == "Here is your proposal."
    assert response.tool_calls == []
    assert response.stop_reason == "end_turn"
    call_kwargs = fake_client.chat.completions.create.call_args.kwargs
    assert call_kwargs["model"] == "qwen2.5:7b"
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
        ollama_provider,
        "OpenAI",
        lambda base_url, api_key: fake_client,
    )

    provider = OllamaProvider(base_url="http://localhost:11434/v1", model="qwen2.5:7b")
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
        ollama_provider,
        "OpenAI",
        lambda base_url, api_key: fake_client,
    )

    provider = OllamaProvider(base_url="http://localhost:11434/v1", model="qwen2.5:7b")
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

    sent_messages = fake_client.chat.completions.create.call_args.kwargs["messages"]
    assert len(sent_messages) == 4
    assert sent_messages[0] == {"role": "system", "content": "be helpful"}
    assert sent_messages[1] == {"role": "user", "content": "plan a campaign"}
    assert sent_messages[2]["role"] == "assistant"
    assert sent_messages[2]["tool_calls"][0]["function"]["name"] == "check_inventory"
    assert sent_messages[3] == {
        "role": "tool",
        "tool_call_id": "call_1",
        "content": '{"slots": []}',
    }


def test_uses_dummy_api_key_no_real_auth_required(monkeypatch):
    """Ollama ignores the API key entirely -- confirm we don't require one
    from settings/env, unlike the real cloud providers."""
    captured = {}

    def fake_openai_init(base_url, api_key):
        captured["base_url"] = base_url
        captured["api_key"] = api_key
        return MagicMock()

    monkeypatch.setattr(ollama_provider, "OpenAI", fake_openai_init)

    OllamaProvider(base_url="http://localhost:11434/v1", model="qwen2.5:7b")

    assert captured["base_url"] == "http://localhost:11434/v1"
    assert captured["api_key"]  # non-empty placeholder, never validated by Ollama
