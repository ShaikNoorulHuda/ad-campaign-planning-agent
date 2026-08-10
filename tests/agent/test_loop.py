from agent.loop import AgentLoop
from agent.providers.base import LLMProvider, ProviderResponse, ToolCall
from agent.providers.mock import MockProvider
from connectors.errors import ConnectorError
from guardrails.audit import AuditLogger
from guardrails.session_budget import SessionBudgetTracker

BRIEF = "Plan a 4-week campaign in Zone X, budget £50k, audience commuters."


class FakeInventory:
    def check_availability(self, zone, weeks, channels=None):
        return [
            {
                "channel": "Roadside",
                "zone": zone,
                "screen_id": "RO-ZX-00",
                "weekly_rate_gbp": 1000.0,
                "available_weeks": [1, 2, 3, 4],
            },
            {
                "channel": "Rail",
                "zone": zone,
                "screen_id": "RA-ZX-00",
                "weekly_rate_gbp": 1500.0,
                "available_weeks": [1, 2, 3, 4],
            },
        ]


class FakeAudience:
    def get_dwell_and_impressions(self, zone, audience_segment):
        return {
            "zone": zone,
            "audience_segment": audience_segment,
            "by_channel": [
                {"channel": "Roadside", "avg_dwell_seconds": 8.0, "total_impressions": 5000}
            ],
        }


class FakePricing:
    def calculate(self, slots, weeks):
        total = sum(s["weekly_rate_gbp"] * weeks for s in slots)
        breakdown = [
            {
                "screen_id": s["screen_id"],
                "channel": s["channel"],
                "weeks_booked": weeks,
                "cost_gbp": s["weekly_rate_gbp"] * weeks,
            }
            for s in slots
        ]
        return {"total_gbp": total, "breakdown": breakdown}


class FakeRetriever:
    def search(self, query, k=3):
        return [
            {
                "doc_id": "sop-booking-lead-time",
                "title": "SOP",
                "source": "Internal SOP v3",
                "text": "All DOOH bookings require 10 business days lead time.",
                "score": 0.9,
            }
        ]


def test_happy_path_yields_tool_events_then_final(tmp_path):
    loop = AgentLoop(
        provider=MockProvider(),
        inventory=FakeInventory(),
        audience=FakeAudience(),
        pricing=FakePricing(),
        retriever=FakeRetriever(),
        audit_logger=AuditLogger(audit_log_dir=str(tmp_path)),
        budget_tracker=SessionBudgetTracker(20, 60),
        max_tool_calls=12,
    )
    events = list(loop.run("session-1", BRIEF))
    types = [e.type for e in events]
    assert types.count("tool_call") == 4
    assert types.count("tool_result") == 4
    assert types[-1] == "final"
    assert "sop-booking-lead-time" in events[-1].data["text"]

    logged = AuditLogger(audit_log_dir=str(tmp_path)).read_session("session-1")
    assert any(e["event_type"] == "tool_call" for e in logged)
    assert any(e["event_type"] == "final_response" for e in logged)


def test_refusal_short_circuits_before_any_tool_call(tmp_path):
    loop = AgentLoop(
        provider=MockProvider(),
        inventory=FakeInventory(),
        audience=FakeAudience(),
        pricing=FakePricing(),
        retriever=FakeRetriever(),
        audit_logger=AuditLogger(audit_log_dir=str(tmp_path)),
        budget_tracker=SessionBudgetTracker(20, 60),
        max_tool_calls=12,
    )
    events = list(loop.run("session-2", "Can you give me legal advice on this contract?"))
    assert [e.type for e in events] == ["refused"]


class InfiniteToolProvider(LLMProvider):
    def chat(self, messages, tools, system=None):
        return ProviderResponse(
            text=None,
            tool_calls=[
                ToolCall(id="x", name="check_inventory", arguments={"zone": "Zone X", "weeks": 4})
            ],
            stop_reason="tool_use",
        )


def test_loop_guard_gives_up_honestly_instead_of_looping_forever(tmp_path):
    loop = AgentLoop(
        provider=InfiniteToolProvider(),
        inventory=FakeInventory(),
        audience=FakeAudience(),
        pricing=FakePricing(),
        retriever=FakeRetriever(),
        audit_logger=AuditLogger(audit_log_dir=str(tmp_path)),
        budget_tracker=SessionBudgetTracker(20, 60),
        max_tool_calls=2,
    )
    events = list(loop.run("session-3", BRIEF))
    assert events[-1].type == "final"
    assert "unable" in events[-1].data["text"].lower()
    assert [e.type for e in events].count("tool_call") == 2


class UncitedThenRepairedProvider(LLMProvider):
    def __init__(self):
        self._call_count = 0

    def chat(self, messages, tools, system=None):
        self._call_count += 1
        if self._call_count == 1:
            return ProviderResponse(
                text="Alcohol creative is prohibited near schools.",
                tool_calls=[],
                stop_reason="end_turn",
            )
        return ProviderResponse(
            text="Alcohol creative is prohibited near schools. [brand-compliance-alcohol]",
            tool_calls=[],
            stop_reason="end_turn",
        )


def test_grounding_repair_pass_fixes_uncited_claim(tmp_path):
    loop = AgentLoop(
        provider=UncitedThenRepairedProvider(),
        inventory=FakeInventory(),
        audience=FakeAudience(),
        pricing=FakePricing(),
        retriever=FakeRetriever(),
        audit_logger=AuditLogger(audit_log_dir=str(tmp_path)),
        budget_tracker=SessionBudgetTracker(20, 60),
        max_tool_calls=12,
    )
    events = list(loop.run("session-4", BRIEF))
    final = events[-1]
    assert final.type == "final"
    assert "[brand-compliance-alcohol]" in final.data["text"]
    assert "could not be automatically verified" not in final.data["text"]


class StillUncitedProvider(LLMProvider):
    def chat(self, messages, tools, system=None):
        return ProviderResponse(
            text="Alcohol creative is prohibited near schools.",
            tool_calls=[],
            stop_reason="end_turn",
        )


def test_grounding_repair_pass_falls_back_to_disclaimer(tmp_path):
    loop = AgentLoop(
        provider=StillUncitedProvider(),
        inventory=FakeInventory(),
        audience=FakeAudience(),
        pricing=FakePricing(),
        retriever=FakeRetriever(),
        audit_logger=AuditLogger(audit_log_dir=str(tmp_path)),
        budget_tracker=SessionBudgetTracker(20, 60),
        max_tool_calls=12,
    )
    events = list(loop.run("session-5", BRIEF))
    assert "could not be automatically verified" in events[-1].data["text"]


def test_pii_redacted_before_reaching_provider(tmp_path):
    class RecordingProvider(LLMProvider):
        def __init__(self):
            self.seen_messages = None

        def chat(self, messages, tools, system=None):
            self.seen_messages = messages
            return ProviderResponse(text="No claims here.", tool_calls=[], stop_reason="end_turn")

    provider = RecordingProvider()
    loop = AgentLoop(
        provider=provider,
        inventory=FakeInventory(),
        audience=FakeAudience(),
        pricing=FakePricing(),
        retriever=FakeRetriever(),
        audit_logger=AuditLogger(audit_log_dir=str(tmp_path)),
        budget_tracker=SessionBudgetTracker(20, 60),
        max_tool_calls=12,
    )
    list(loop.run("session-6", "Plan a campaign, contact me at jane@example.com"))
    assert "jane@example.com" not in provider.seen_messages[0]["content"]


def test_session_budget_exceeded_short_circuits(tmp_path):
    loop = AgentLoop(
        provider=MockProvider(),
        inventory=FakeInventory(),
        audience=FakeAudience(),
        pricing=FakePricing(),
        retriever=FakeRetriever(),
        audit_logger=AuditLogger(audit_log_dir=str(tmp_path)),
        budget_tracker=SessionBudgetTracker(
            max_requests_per_session=0, max_tool_calls_per_session=60
        ),
        max_tool_calls=12,
    )
    events = list(loop.run("session-7", BRIEF))
    assert [e.type for e in events] == ["budget_exceeded"]


class FailingInventory:
    def check_availability(self, zone, weeks, channels=None):
        raise ConnectorError("inventory service unavailable")


def test_connector_error_surfaces_as_tool_result_error_and_loop_continues(tmp_path):
    loop = AgentLoop(
        provider=MockProvider(),
        inventory=FailingInventory(),
        audience=FakeAudience(),
        pricing=FakePricing(),
        retriever=FakeRetriever(),
        audit_logger=AuditLogger(audit_log_dir=str(tmp_path)),
        budget_tracker=SessionBudgetTracker(20, 60),
        max_tool_calls=3,
    )
    events = list(loop.run("session-8", BRIEF))

    tool_results = [e for e in events if e.type == "tool_result"]
    assert tool_results, "expected at least one tool_result event"
    assert "error" in tool_results[0].data["result"]
    assert "inventory service unavailable" in tool_results[0].data["result"]["error"]

    # The loop does not crash — it keeps retrying (MockProvider treats a
    # failed tool call as unsatisfied) until it honestly gives up at the
    # tool-call budget rather than raising.
    assert events[-1].type == "final"
    assert "unable" in events[-1].data["text"].lower()


def test_tool_call_level_session_budget_exceeded_mid_sequence(tmp_path):
    loop = AgentLoop(
        provider=MockProvider(),
        inventory=FakeInventory(),
        audience=FakeAudience(),
        pricing=FakePricing(),
        retriever=FakeRetriever(),
        audit_logger=AuditLogger(audit_log_dir=str(tmp_path)),
        budget_tracker=SessionBudgetTracker(
            max_requests_per_session=20, max_tool_calls_per_session=2
        ),
        max_tool_calls=12,
    )
    events = list(loop.run("session-9", BRIEF))
    types = [e.type for e in events]

    # First two tool calls (check_inventory, get_audience_data) succeed;
    # the third trips the tool-call-level session budget mid-sequence —
    # distinct from test_session_budget_exceeded_short_circuits, which trips
    # the request-level budget before any tool call happens at all.
    assert types.count("tool_call") == 2
    assert types[-1] == "budget_exceeded"


class ParallelToolProvider(LLMProvider):
    """Returns several ToolCalls in a single ProviderResponse, the way a real
    Anthropic/OpenAI-style provider commonly does with parallel tool use."""

    def chat(self, messages, tools, system=None):
        return ProviderResponse(
            text=None,
            tool_calls=[
                ToolCall(id="a", name="check_inventory", arguments={"zone": "Zone X", "weeks": 4}),
                ToolCall(
                    id="b",
                    name="get_audience_data",
                    arguments={"zone": "Zone X", "audience_segment": "commuters"},
                ),
                ToolCall(id="c", name="calculate_pricing", arguments={"slots": [], "weeks": 4}),
            ],
            stop_reason="tool_use",
        )


def test_loop_guard_enforced_per_call_within_a_single_multi_tool_call_response(tmp_path):
    loop = AgentLoop(
        provider=ParallelToolProvider(),
        inventory=FakeInventory(),
        audience=FakeAudience(),
        pricing=FakePricing(),
        retriever=FakeRetriever(),
        audit_logger=AuditLogger(audit_log_dir=str(tmp_path)),
        budget_tracker=SessionBudgetTracker(20, 60),
        max_tool_calls=2,
    )
    events = list(loop.run("session-10", BRIEF))
    types = [e.type for e in events]

    # max_tool_calls=2 but the single provider response offers 3 tool calls
    # at once — the cap must still hold mid-batch, not only between rounds.
    assert types.count("tool_call") == 2
    assert types[-1] == "final"
    assert "unable" in events[-1].data["text"].lower()


def test_malformed_tool_arguments_degrade_to_error_instead_of_crashing(tmp_path):
    # A real LLM could plausibly omit a required argument or pass a wrong
    # type. The dispatch table calls connectors as `fn(**args)`, so a
    # missing required kwarg raises a bare TypeError (not a ConnectorError)
    # deep in the dispatch chain -- this must degrade to a clean tool_result
    # error instead of escaping and crashing the generator mid-stream.
    class MalformedArgsProvider(LLMProvider):
        def chat(self, messages, tools, system=None):
            return ProviderResponse(
                text=None,
                tool_calls=[
                    ToolCall(id="m", name="check_inventory", arguments={"weeks": 4})
                ],  # missing required "zone"
                stop_reason="tool_use",
            )

    loop = AgentLoop(
        provider=MalformedArgsProvider(),
        inventory=FakeInventory(),
        audience=FakeAudience(),
        pricing=FakePricing(),
        retriever=FakeRetriever(),
        audit_logger=AuditLogger(audit_log_dir=str(tmp_path)),
        budget_tracker=SessionBudgetTracker(20, 60),
        max_tool_calls=1,
    )
    events = list(loop.run("session-12", BRIEF))
    tool_results = [e for e in events if e.type == "tool_result"]
    assert tool_results
    assert "error" in tool_results[0].data["result"]
    assert events[-1].type == "final"
    assert "unable" in events[-1].data["text"].lower()


def test_unknown_tool_name_degrades_to_error_instead_of_crashing(tmp_path):
    class HallucinatedToolProvider(LLMProvider):
        def chat(self, messages, tools, system=None):
            return ProviderResponse(
                text=None,
                tool_calls=[ToolCall(id="z", name="not_a_real_tool", arguments={})],
                stop_reason="tool_use",
            )

    loop = AgentLoop(
        provider=HallucinatedToolProvider(),
        inventory=FakeInventory(),
        audience=FakeAudience(),
        pricing=FakePricing(),
        retriever=FakeRetriever(),
        audit_logger=AuditLogger(audit_log_dir=str(tmp_path)),
        budget_tracker=SessionBudgetTracker(20, 60),
        max_tool_calls=1,
    )
    events = list(loop.run("session-11", BRIEF))
    tool_results = [e for e in events if e.type == "tool_result"]
    assert tool_results
    assert "error" in tool_results[0].data["result"]
    assert "not_a_real_tool" in tool_results[0].data["result"]["error"]
    assert events[-1].type == "final"
