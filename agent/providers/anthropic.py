"""Anthropic Claude adapter. This is the only file in the codebase that
imports the `anthropic` SDK — swapping providers never touches agent/loop.py.
"""

import json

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
            max_tokens=8192,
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
        i = 0
        while i < len(messages):
            m = messages[i]
            if m["role"] == "user":
                out.append({"role": "user", "content": m["content"]})
                i += 1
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
                i += 1
            elif m["role"] == "tool":
                # Anthropic's API expects every tool_result block for one
                # parallel tool-use turn combined into a SINGLE user message
                # -- coalesce a consecutive run of tool-role input messages
                # into one output message instead of emitting one user
                # message per tool result (agent/loop.py explicitly
                # supports parallel tool use; splitting them here would
                # train against that).
                tool_result_blocks = []
                while i < len(messages) and messages[i]["role"] == "tool":
                    tm = messages[i]
                    block = {
                        "type": "tool_result",
                        "tool_use_id": tm["tool_call_id"],
                        "content": tm["content"],
                    }
                    if self._is_error_content(tm["content"]):
                        block["is_error"] = True
                    tool_result_blocks.append(block)
                    i += 1
                out.append({"role": "user", "content": tool_result_blocks})
            else:
                i += 1
        return out

    @staticmethod
    def _is_error_content(content: str) -> bool:
        """True if a tool_result's content string is a JSON object carrying
        an "error" key — the shape agent/loop.py's dispatch failure path
        produces (`{"error": str(exc)}`)."""
        try:
            parsed = json.loads(content)
        except (TypeError, ValueError):
            return False
        return isinstance(parsed, dict) and "error" in parsed
