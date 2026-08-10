import json

from agent.providers.mock import MockProvider

BRIEF = "Plan a 4-week campaign in Zone X, budget £50k, audience commuters."


def _tool_message(name, result):
    return {"role": "tool", "tool_call_id": "x", "name": name, "content": json.dumps(result)}


def test_first_call_requests_inventory():
    provider = MockProvider()
    response = provider.chat(messages=[{"role": "user", "content": BRIEF}], tools=[])
    assert response.stop_reason == "tool_use"
    assert response.tool_calls[0].name == "check_inventory"
    assert response.tool_calls[0].arguments == {"zone": "Zone X", "weeks": 4}


def test_full_flow_reaches_final_with_citation_no_replan():
    provider = MockProvider()
    inventory_result = [
        {
            "channel": "Roadside",
            "zone": "Zone X",
            "screen_id": "RO-ZX-00",
            "weekly_rate_gbp": 1000.0,
            "available_weeks": [1, 2, 3, 4],
        },
        {
            "channel": "Rail",
            "zone": "Zone X",
            "screen_id": "RA-ZX-00",
            "weekly_rate_gbp": 1500.0,
            "available_weeks": [1, 2, 3, 4],
        },
    ]
    audience_result = {
        "zone": "Zone X",
        "audience_segment": "commuters",
        "by_channel": [
            {"channel": "Roadside", "avg_dwell_seconds": 8.0, "total_impressions": 5000},
            {"channel": "Rail", "avg_dwell_seconds": 25.0, "total_impressions": 9000},
        ],
    }
    pricing_result = {
        "total_gbp": 10000.0,
        "breakdown": [
            {"screen_id": "RO-ZX-00", "channel": "Roadside", "weeks_booked": 4, "cost_gbp": 4000.0},
            {"screen_id": "RA-ZX-00", "channel": "Rail", "weeks_booked": 4, "cost_gbp": 6000.0},
        ],
    }
    compliance_result = [
        {
            "doc_id": "sop-booking-lead-time",
            "title": "SOP — Minimum Booking Lead Times",
            "source": "Internal SOP v3",
            "text": "All DOOH bookings require...",
            "score": 0.8,
        },
    ]

    messages = [{"role": "user", "content": BRIEF}]
    step1 = provider.chat(messages=messages, tools=[])
    assert step1.tool_calls[0].name == "check_inventory"
    messages.append(_tool_message("check_inventory", inventory_result))

    step2 = provider.chat(messages=messages, tools=[])
    assert step2.tool_calls[0].name == "get_audience_data"
    messages.append(_tool_message("get_audience_data", audience_result))

    step3 = provider.chat(messages=messages, tools=[])
    assert step3.tool_calls[0].name == "calculate_pricing"
    messages.append(_tool_message("calculate_pricing", pricing_result))

    step4 = provider.chat(messages=messages, tools=[])
    assert step4.tool_calls[0].name == "search_compliance"
    messages.append(_tool_message("search_compliance", compliance_result))

    final = provider.chat(messages=messages, tools=[])
    assert final.stop_reason == "end_turn"
    assert "sop-booking-lead-time" in final.text
    assert "£10,000" in final.text


def test_over_budget_triggers_replan_then_continues():
    """Verify replan drops most expensive channel (by actual cost), continues to compliance, and proposal reflects success."""
    provider = MockProvider()
    inventory_result = [
        {
            "channel": "Roadside",
            "zone": "Zone X",
            "screen_id": "RO-ZX-00",
            "weekly_rate_gbp": 1000.0,
            "available_weeks": [1, 2, 3, 4],
        },
        {
            "channel": "Airport",
            "zone": "Zone X",
            "screen_id": "AI-ZX-00",
            "weekly_rate_gbp": 9000.0,
            "available_weeks": [1, 2, 3, 4],
        },
    ]
    over_budget_pricing = {
        "total_gbp": 40000.0,
        "breakdown": [
            {"screen_id": "RO-ZX-00", "channel": "Roadside", "weeks_booked": 4, "cost_gbp": 4000.0},
            {"screen_id": "AI-ZX-00", "channel": "Airport", "weeks_booked": 4, "cost_gbp": 36000.0},
        ],
    }
    audience_result = {"zone": "Zone X", "audience_segment": "commuters", "by_channel": []}

    messages = [
        {
            "role": "user",
            "content": "Plan a 4-week campaign in Zone X, budget £5k, audience commuters.",
        }
    ]
    messages.append(_tool_message("check_inventory", inventory_result))
    messages.append(_tool_message("get_audience_data", audience_result))

    step = provider.chat(messages=messages, tools=[])
    assert step.tool_calls[0].name == "calculate_pricing"
    messages.append(_tool_message("calculate_pricing", over_budget_pricing))

    replan_step = provider.chat(messages=messages, tools=[])
    assert replan_step.tool_calls[0].name == "calculate_pricing"
    replanned_slots = replan_step.tool_calls[0].arguments["slots"]
    # Verify Airport (most expensive at £36k) was dropped
    assert all(s["channel"] != "Airport" for s in replanned_slots)

    # After replan, provide under-budget pricing result
    replanned_pricing = {
        "total_gbp": 4000.0,
        "breakdown": [
            {"screen_id": "RO-ZX-00", "channel": "Roadside", "weeks_booked": 4, "cost_gbp": 4000.0},
        ],
    }
    messages.append(_tool_message("calculate_pricing", replanned_pricing))

    # Should now proceed to search_compliance (not another pricing call)
    compliance_step = provider.chat(messages=messages, tools=[])
    assert compliance_step.tool_calls[0].name == "search_compliance"

    # Add compliance result and verify final proposal
    compliance_result = [
        {
            "doc_id": "replan-test",
            "title": "Test Doc",
            "source": "Test",
            "text": "Test content...",
            "score": 0.9,
        },
    ]
    messages.append(_tool_message("search_compliance", compliance_result))

    final = provider.chat(messages=messages, tools=[])
    assert final.stop_reason == "end_turn"
    # Verify the proposal reflects that replanning succeeded and fits within budget
    assert "initial channel mix exceeded budget" in final.text
    assert "fit within the stated budget" in final.text
    assert "£4,000" in final.text


def test_replan_still_over_budget_does_not_retry():
    """Verify that if replan result is still over budget, we stop and don't request a third pricing."""
    provider = MockProvider()
    inventory_result = [
        {
            "channel": "Roadside",
            "zone": "Zone X",
            "screen_id": "RO-ZX-00",
            "weekly_rate_gbp": 1000.0,
            "available_weeks": [1, 2, 3, 4],
        },
        {
            "channel": "Airport",
            "zone": "Zone X",
            "screen_id": "AI-ZX-00",
            "weekly_rate_gbp": 9000.0,
            "available_weeks": [1, 2, 3, 4],
        },
    ]
    over_budget_pricing = {
        "total_gbp": 40000.0,
        "breakdown": [
            {"screen_id": "RO-ZX-00", "channel": "Roadside", "weeks_booked": 4, "cost_gbp": 4000.0},
            {"screen_id": "AI-ZX-00", "channel": "Airport", "weeks_booked": 4, "cost_gbp": 36000.0},
        ],
    }
    audience_result = {"zone": "Zone X", "audience_segment": "commuters", "by_channel": []}

    messages = [
        {
            "role": "user",
            "content": "Plan a 4-week campaign in Zone X, budget £5k, audience commuters.",
        }
    ]
    messages.append(_tool_message("check_inventory", inventory_result))
    messages.append(_tool_message("get_audience_data", audience_result))
    messages.append(_tool_message("calculate_pricing", over_budget_pricing))

    replan_step = provider.chat(messages=messages, tools=[])
    assert replan_step.tool_calls[0].name == "calculate_pricing"
    messages.append(_tool_message("calculate_pricing", over_budget_pricing))  # Still over budget

    # Should proceed to search_compliance (not request a third pricing call)
    next_step = provider.chat(messages=messages, tools=[])
    assert next_step.tool_calls[0].name == "search_compliance"

    # Add compliance result and verify final proposal reflects it's still over budget
    compliance_result = [
        {"doc_id": "test-doc", "title": "Test", "source": "Test", "text": "Test...", "score": 0.9},
    ]
    messages.append(_tool_message("search_compliance", compliance_result))

    final = provider.chat(messages=messages, tools=[])
    assert final.stop_reason == "end_turn"
    # Verify the proposal reflects that replanning happened but didn't succeed
    assert "initial channel mix exceeded budget" in final.text
    assert "still exceeds budget" in final.text
    assert "consider reducing weeks" in final.text
