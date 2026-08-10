"""Anthropic Claude adapter. This is the only file in the codebase that
imports the `anthropic` SDK — swapping providers never touches agent/loop.py.
"""

import anthropic

from agent.providers.base import LLMProvider, ProviderResponse, ToolCall


class AnthropicProvider(LLMProvider):
    def __init__(self, api_key: str, model: str):
        self._client = anthropic.Anthropic(api_key=api_key)
        self._model = model

    def chat(
        self, messages: list[dict], tools: list[dict], system: str | None = None
    ) -> ProviderResponse:
        response = self._client.messages.create(
            model=self._model,
            max_tokens=2048,
            system=system or "",
            messages=self._to_anthropic_messages(messages),
            tools=[
                {
                    "name": t["name"],
                    "description": t["description"],
                    "input_schema": t["input_schema"],
                }
                for t in tools
            ],
        )
        text = None
        tool_calls = []
        for block in response.content:
            if block.type == "text":
                text = (text or "") + block.text
            elif block.type == "tool_use":
                tool_calls.append(ToolCall(id=block.id, name=block.name, arguments=block.input))
        stop_reason = "tool_use" if response.stop_reason == "tool_use" else "end_turn"
        return ProviderResponse(text=text, tool_calls=tool_calls, stop_reason=stop_reason)

    def _to_anthropic_messages(self, messages: list[dict]) -> list[dict]:
        out = []
        for m in messages:
            if m["role"] == "user":
                out.append({"role": "user", "content": m["content"]})
            elif m["role"] == "assistant":
                if m.get("tool_calls"):
                    out.append(
                        {
                            "role": "assistant",
                            "content": [
                                {
                                    "type": "tool_use",
                                    "id": tc["id"],
                                    "name": tc["name"],
                                    "input": tc["arguments"],
                                }
                                for tc in m["tool_calls"]
                            ],
                        }
                    )
                else:
                    out.append({"role": "assistant", "content": m["content"]})
            elif m["role"] == "tool":
                out.append(
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": m["tool_call_id"],
                                "content": m["content"],
                            }
                        ],
                    }
                )
        return out
