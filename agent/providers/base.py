"""Provider-agnostic LLM interface. Every provider (mock/Anthropic/Azure OpenAI)
implements this same shape so agent/loop.py never branches on vendor."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass
class ProviderResponse:
    text: str | None
    tool_calls: list[ToolCall] = field(default_factory=list)
    stop_reason: str = "end_turn"  # "end_turn" | "tool_use"


class LLMProvider(ABC):
    @abstractmethod
    def chat(
        self, messages: list[dict], tools: list[dict], system: str | None = None
    ) -> ProviderResponse: ...
