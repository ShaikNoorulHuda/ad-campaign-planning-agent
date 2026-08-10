"""Azure OpenAI adapter. This is the only file in the codebase that imports
the `openai` SDK's Azure client — swapping providers never touches
agent/loop.py. This is the JD-first provider path.
"""

import json

from openai import AzureOpenAI

from agent.providers.base import LLMProvider, ProviderResponse, ToolCall


class AzureOpenAIProvider(LLMProvider):
    def __init__(self, api_key: str, endpoint: str, deployment: str, api_version: str):
        self._client = AzureOpenAI(
            api_key=api_key, azure_endpoint=endpoint, api_version=api_version
        )
        self._deployment = deployment

    def chat(
        self, messages: list[dict], tools: list[dict], system: str | None = None
    ) -> ProviderResponse:
        response = self._client.chat.completions.create(
            model=self._deployment,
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
