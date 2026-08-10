"""Ollama adapter — local LLM inference, no API key, no network egress.

Ollama exposes an OpenAI-compatible /v1/chat/completions endpoint, so this
reuses the `openai` SDK's plain client (not the Azure one) pointed at a
local base_url instead of talking to a real HTTP wrapper by hand. The
translation logic is structurally identical to azure_openai.py's — kept as
its own file per the one-file-per-vendor convention (ADR-001), since a
local runtime is a genuinely different swap point than a cloud vendor even
when today's wire format happens to match.

Requires Ollama running locally (`ollama serve`, or the desktop app) and a
tool-calling-capable model pulled (e.g. `ollama pull qwen2.5:7b`) — small
models with weak function-calling support (e.g. llama3.2:1b) may not
reliably emit tool_calls at all.
"""

import json

from openai import OpenAI

from agent.providers.base import LLMProvider, ProviderResponse, ToolCall


class OllamaProvider(LLMProvider):
    def __init__(self, base_url: str, model: str):
        # Ollama does not check the API key at all; a non-empty placeholder
        # is required only because the openai SDK's client refuses to
        # construct without one.
        self._client = OpenAI(base_url=base_url, api_key="ollama")
        self._model = model

    def chat(
        self, messages: list[dict], tools: list[dict], system: str | None = None
    ) -> ProviderResponse:
        response = self._client.chat.completions.create(
            model=self._model,
            messages=self._to_openai_messages(messages, system),
            tools=[
                {
                    "type": "function",
                    "function": {
                        "name": t["name"],
                        "description": t["description"],
                        "parameters": t["input_schema"],
                    },
                }
                for t in tools
            ],
        )
        message = response.choices[0].message
        tool_calls = []
        if message.tool_calls:
            for tc in message.tool_calls:
                tool_calls.append(
                    ToolCall(
                        id=tc.id, name=tc.function.name, arguments=json.loads(tc.function.arguments)
                    )
                )
        stop_reason = "tool_use" if tool_calls else "end_turn"
        return ProviderResponse(
            text=message.content, tool_calls=tool_calls, stop_reason=stop_reason
        )

    def _to_openai_messages(self, messages: list[dict], system: str | None) -> list[dict]:
        out = []
        if system:
            out.append({"role": "system", "content": system})
        for m in messages:
            if m["role"] == "user":
                out.append({"role": "user", "content": m["content"]})
            elif m["role"] == "assistant":
                if m.get("tool_calls"):
                    out.append(
                        {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": tc["id"],
                                    "type": "function",
                                    "function": {
                                        "name": tc["name"],
                                        "arguments": json.dumps(tc["arguments"]),
                                    },
                                }
                                for tc in m["tool_calls"]
                            ],
                        }
                    )
                else:
                    out.append({"role": "assistant", "content": m["content"]})
            elif m["role"] == "tool":
                out.append(
                    {"role": "tool", "tool_call_id": m["tool_call_id"], "content": m["content"]}
                )
        return out
