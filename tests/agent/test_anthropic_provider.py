from types import SimpleNamespace
from unittest.mock import MagicMock

import agent.providers.anthropic as anthropic_provider
from agent.providers.anthropic import AnthropicProvider


def test_translates_text_only_response(monkeypatch):
    fake_client = MagicMock()
    fake_client.messages.create.return_value = SimpleNamespace(
        content=[SimpleNamespace(type="text", text="Here is your proposal.")],
        stop_reason="end_turn",
    )
    monkeypatch.setattr(anthropic_provider.anthropic, "Anthropic", lambda api_key: fake_client)

    provider = AnthropicProvider(api_key="test-key", model="claude-sonnet-5")
    response = provider.chat(
        messages=[{"role": "user", "content": "hi"}], tools=[], system="be helpful"
    )

    assert response.text == "Here is your proposal."
    assert response.tool_calls == []
    assert response.stop_reason == "end_turn"
    fake_client.messages.create.assert_called_once()
    assert fake_client.messages.create.call_args.kwargs["system"] == "be helpful"


def test_translates_tool_use_response(monkeypatch):
    fake_client = MagicMock()
    fake_client.messages.create.return_value = SimpleNamespace(
        content=[
            SimpleNamespace(
                type="tool_use",
                id="call_1",
                name="check_inventory",
                input={"zone": "Zone X", "weeks": 4},
            )
        ],
        stop_reason="tool_use",
    )
    monkeypatch.setattr(anthropic_provider.anthropic, "Anthropic", lambda api_key: fake_client)

    provider = AnthropicProvider(api_key="test-key", model="claude-sonnet-5")
    response = provider.chat(messages=[{"role": "user", "content": "hi"}], tools=[])

    assert response.stop_reason == "tool_use"
    assert response.tool_calls[0].name == "check_inventory"
    assert response.tool_calls[0].arguments == {"zone": "Zone X", "weeks": 4}


def test_translates_multiturn_conversation_with_tool_result(monkeypatch):
    fake_client = MagicMock()
    fake_client.messages.create.return_value = SimpleNamespace(
        content=[SimpleNamespace(type="text", text="Here is your proposal.")],
        stop_reason="end_turn",
    )
    monkeypatch.setattr(anthropic_provider.anthropic, "Anthropic", lambda api_key: fake_client)

    provider = AnthropicProvider(api_key="test-key", model="claude-sonnet-5")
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
    response = provider.chat(messages=messages, tools=[])

    assert response.text == "Here is your proposal."
    assert response.stop_reason == "end_turn"

    # Verify the translated message format sent to Anthropic API
    sent_messages = fake_client.messages.create.call_args.kwargs["messages"]
    assert len(sent_messages) == 3

    # First message: user message passthrough
    assert sent_messages[0]["role"] == "user"
    assert sent_messages[0]["content"] == "plan a campaign"

    # Second message: assistant with tool_use (translated from tool_calls)
    assert sent_messages[1]["role"] == "assistant"
    assert isinstance(sent_messages[1]["content"], list)
    assert len(sent_messages[1]["content"]) == 1
    assert sent_messages[1]["content"][0]["type"] == "tool_use"
    assert sent_messages[1]["content"][0]["id"] == "call_1"
    assert sent_messages[1]["content"][0]["name"] == "check_inventory"
    assert sent_messages[1]["content"][0]["input"] == {"zone": "Zone X", "weeks": 4}

    # Third message: tool result (translated from tool role to user with tool_result content)
    assert sent_messages[2]["role"] == "user"
    assert isinstance(sent_messages[2]["content"], list)
    assert len(sent_messages[2]["content"]) == 1
    assert sent_messages[2]["content"][0]["type"] == "tool_result"
    assert sent_messages[2]["content"][0]["tool_use_id"] == "call_1"
    assert sent_messages[2]["content"][0]["content"] == '{"slots": []}'
