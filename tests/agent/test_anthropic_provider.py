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


def test_max_tokens_is_8192(monkeypatch):
    fake_client = MagicMock()
    fake_client.messages.create.return_value = SimpleNamespace(
        content=[SimpleNamespace(type="text", text="ok")],
        stop_reason="end_turn",
    )
    monkeypatch.setattr(anthropic_provider.anthropic, "Anthropic", lambda api_key: fake_client)

    provider = AnthropicProvider(api_key="test-key", model="claude-sonnet-5")
    provider.chat(messages=[{"role": "user", "content": "hi"}], tools=[])

    assert fake_client.messages.create.call_args.kwargs["max_tokens"] == 8192


def test_parallel_tool_results_coalesce_into_one_user_message(monkeypatch):
    # Anthropic's API expects all tool_result blocks belonging to one
    # parallel tool-use turn combined into a single user message, not split
    # across several -- agent/loop.py explicitly supports parallel tool use
    # (several ToolCalls per provider response), so several consecutive
    # `role: "tool"` input messages must coalesce into ONE output message.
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
                {"id": "call_1", "name": "check_inventory", "arguments": {"zone": "Zone X"}},
                {"id": "call_2", "name": "get_audience_data", "arguments": {"zone": "Zone X"}},
                {"id": "call_3", "name": "calculate_pricing", "arguments": {"weeks": 4}},
            ],
        },
        {
            "role": "tool",
            "tool_call_id": "call_1",
            "name": "check_inventory",
            "content": '{"slots": []}',
        },
        {
            "role": "tool",
            "tool_call_id": "call_2",
            "name": "get_audience_data",
            "content": '{"error": "audience service unavailable"}',
        },
        {
            "role": "tool",
            "tool_call_id": "call_3",
            "name": "calculate_pricing",
            "content": '{"total_gbp": 1000}',
        },
    ]
    provider.chat(messages=messages, tools=[])

    sent_messages = fake_client.messages.create.call_args.kwargs["messages"]

    # user, assistant tool_use, ONE coalesced user tool_result message.
    assert len(sent_messages) == 3
    tool_result_message = sent_messages[2]
    assert tool_result_message["role"] == "user"
    assert len(tool_result_message["content"]) == 3

    ids = [block["tool_use_id"] for block in tool_result_message["content"]]
    assert ids == ["call_1", "call_2", "call_3"]

    for block in tool_result_message["content"]:
        assert block["type"] == "tool_result"

    # Only the error-shaped tool result is flagged is_error.
    assert tool_result_message["content"][0].get("is_error") is not True
    assert tool_result_message["content"][1]["is_error"] is True
    assert tool_result_message["content"][2].get("is_error") is not True
