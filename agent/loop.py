"""Explicit tool-calling orchestration loop — no agent framework.

Wires an LLMProvider, the tool dispatch table, and every guardrail
together. This file is the single inspectable place the whole "agentic"
story in this project lives: nothing about tool selection, budgets, or
grounding happens implicitly elsewhere.
"""

import dataclasses
import json
from dataclasses import dataclass
from typing import Iterator

from agent.prompts import SYSTEM_PROMPT
from agent.providers.base import LLMProvider
from agent.tools import TOOL_SCHEMAS, build_dispatch_table
from connectors.errors import ConnectorError
from guardrails.audit import AuditLogger
from guardrails.grounding import (
    DISCLAIMER_BANNER,
    build_repair_prompt,
    find_uncited_claims,
    grounding_score,
)
from guardrails.pii import redact_pii
from guardrails.refusal import REFUSAL_MESSAGE, is_out_of_scope
from guardrails.session_budget import SessionBudgetExceeded, SessionBudgetTracker

_GIVE_UP_MESSAGE = (
    "I was unable to complete a full plan within my tool-call budget. "
    "Here is what I could confirm before stopping — please ask me to continue "
    "or narrow the brief."
)


@dataclass
class AgentEvent:
    type: str  # "tool_call" | "tool_result" | "final" | "refused" | "budget_exceeded"
    data: dict


class AgentLoop:
    def __init__(
        self,
        provider: LLMProvider,
        inventory,
        audience,
        pricing,
        retriever,
        audit_logger: AuditLogger,
        budget_tracker: SessionBudgetTracker,
        max_tool_calls: int,
    ):
        self._provider = provider
        self._dispatch = build_dispatch_table(inventory, audience, pricing, retriever)
        self._audit = audit_logger
        self._budget = budget_tracker
        self._max_tool_calls = max_tool_calls

    def run(self, session_id: str, user_message: str) -> Iterator[AgentEvent]:
        try:
            self._budget.check_and_increment_request(session_id)
        except SessionBudgetExceeded:
            self._audit.log_event(session_id, "guardrail_budget_exceeded", {"stage": "request"})
            yield AgentEvent("budget_exceeded", {"message": "Session request budget exhausted."})
            return

        if is_out_of_scope(user_message):
            self._audit.log_event(
                session_id, "guardrail_refusal", {"message": redact_pii(user_message)}
            )
            yield AgentEvent("refused", {"message": REFUSAL_MESSAGE})
            return

        messages = [{"role": "user", "content": redact_pii(user_message)}]
        tool_call_count = 0

        while True:
            response = self._provider.chat(
                messages=messages, tools=TOOL_SCHEMAS, system=SYSTEM_PROMPT
            )

            if response.stop_reason == "tool_use" and response.tool_calls:
                messages.append(
                    {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {"id": tc.id, "name": tc.name, "arguments": tc.arguments}
                            for tc in response.tool_calls
                        ],
                    }
                )

                for tool_call in response.tool_calls:
                    # Checked per individual tool call, not per provider round: a
                    # provider may return several ToolCalls in one response
                    # (real Anthropic/OpenAI-style parallel tool use), and the
                    # cap must hold even mid-batch.
                    if tool_call_count >= self._max_tool_calls:
                        yield from self._give_up(session_id)
                        return

                    try:
                        self._budget.check_and_increment_tool_call(session_id)
                    except SessionBudgetExceeded:
                        self._audit.log_event(
                            session_id, "guardrail_budget_exceeded", {"stage": "tool_call"}
                        )
                        yield AgentEvent(
                            "budget_exceeded", {"message": "Session tool-call budget exhausted."}
                        )
                        return

                    tool_call_count += 1
                    self._audit.log_event(
                        session_id,
                        "tool_call",
                        {"name": tool_call.name, "arguments": tool_call.arguments},
                    )
                    yield AgentEvent(
                        "tool_call",
                        {
                            "id": tool_call.id,
                            "name": tool_call.name,
                            "arguments": tool_call.arguments,
                        },
                    )

                    try:
                        if tool_call.name not in self._dispatch:
                            raise ConnectorError(f"unknown tool: {tool_call.name!r}")
                        raw_result = self._dispatch[tool_call.name](tool_call.arguments)
                        result_payload = self._to_jsonable(raw_result)
                    except (ConnectorError, TypeError, ValueError, KeyError) as exc:
                        # Broad on purpose: a real LLM can plausibly pass
                        # malformed tool arguments that trigger KeyError/
                        # TypeError/ValueError deep in the dispatch chain
                        # (not just the ConnectorError connectors raise
                        # deliberately). Any of these must degrade to a
                        # clean tool_result error instead of crashing the
                        # generator mid-SSE-stream.
                        result_payload = {"error": str(exc)}

                    self._audit.log_event(
                        session_id,
                        "tool_result",
                        {"name": tool_call.name, "result": result_payload},
                    )
                    yield AgentEvent(
                        "tool_result",
                        {"id": tool_call.id, "name": tool_call.name, "result": result_payload},
                    )

                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "name": tool_call.name,
                            "content": json.dumps(result_payload),
                        }
                    )
                continue

            # Redact before any grounding check runs, not after: the score
            # reported to the client/audit-log/MLflow must be computed
            # against the same bytes that decided whether to repair, not a
            # different (unredacted) version of the text.
            final_text = redact_pii(response.text or "")
            uncited = find_uncited_claims(final_text)
            if uncited:
                self._audit.log_event(session_id, "grounding_repair", {"uncited_claims": uncited})
                messages.append({"role": "assistant", "content": final_text})
                messages.append({"role": "user", "content": build_repair_prompt(uncited)})
                repaired = self._provider.chat(
                    messages=messages, tools=TOOL_SCHEMAS, system=SYSTEM_PROMPT
                )
                final_text = redact_pii(repaired.text or final_text)
                if find_uncited_claims(final_text):
                    final_text = f"{DISCLAIMER_BANNER}\n\n{final_text}"

            score = grounding_score(final_text)
            self._audit.log_event(
                session_id, "final_response", {"text": final_text, "grounding_score": score}
            )
            yield AgentEvent("final", {"text": final_text, "grounding_score": score})
            return

    def _give_up(self, session_id: str) -> Iterator[AgentEvent]:
        self._audit.log_event(
            session_id,
            "final_response",
            {"text": _GIVE_UP_MESSAGE, "gave_up": True, "grounding_score": 1.0},
        )
        yield AgentEvent("final", {"text": _GIVE_UP_MESSAGE, "grounding_score": 1.0})

    @staticmethod
    def _to_jsonable(result):
        if isinstance(result, list):
            return [AgentLoop._to_jsonable(item) for item in result]
        if dataclasses.is_dataclass(result) and not isinstance(result, type):
            return dataclasses.asdict(result)
        return result
