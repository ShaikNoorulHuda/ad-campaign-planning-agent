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
    response = provider.chat(messages=[{"role": "user", "content": "hi"}], tools=[], system="be helpful")

    assert response.text == "Here is your proposal."
    assert response.tool_calls == []
    assert response.stop_reason == "end_turn"
    fake_client.messages.create.assert_called_once()
    assert fake_client.messages.create.call_args.kwargs["system"] == "be helpful"


def test_translates_tool_use_response(monkeypatch):
    fake_client = MagicMock()
    fake_client.messages.create.return_value = SimpleNamespace(
        content=[
            SimpleNamespace(type="tool_use", id="call_1", name="check_inventory",
                             input={"zone": "Zone X", "weeks": 4})
        ],
        stop_reason="tool_use",
    )
    monkeypatch.setattr(anthropic_provider.anthropic, "Anthropic", lambda api_key: fake_client)

    provider = AnthropicProvider(api_key="test-key", model="claude-sonnet-5")
    response = provider.chat(messages=[{"role": "user", "content": "hi"}], tools=[])

    assert response.stop_reason == "tool_use"
    assert response.tool_calls[0].name == "check_inventory"
    assert response.tool_calls[0].arguments == {"zone": "Zone X", "weeks": 4}
