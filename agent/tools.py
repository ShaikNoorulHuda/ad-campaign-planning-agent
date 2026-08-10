"""Tool schemas the LLM sees, and the dispatch table wiring tool calls to
connectors/RAG. This is the single visible, inspectable artifact mapping
LLM-callable tools to real code — nothing about tool-calling is implicit or
buried in the orchestration loop.
"""

from typing import Callable

TOOL_SCHEMAS: list[dict] = [
    {
        "name": "check_inventory",
        "description": "Check DOOH screen/slot availability for a zone, optionally filtered by channel (Roadside, Rail, Mall, Airport).",
        "input_schema": {
            "type": "object",
            "properties": {
                "zone": {"type": "string"},
                "weeks": {"type": "integer"},
                "channels": {
                    "type": "array",
                    "items": {"type": "string", "enum": ["Roadside", "Rail", "Mall", "Airport"]},
                },
            },
            "required": ["zone", "weeks"],
        },
    },
    {
        "name": "get_audience_data",
        "description": "Get aggregated dwell-time and impressions data for a zone and audience segment, broken down by channel.",
        "input_schema": {
            "type": "object",
            "properties": {
                "zone": {"type": "string"},
                "audience_segment": {"type": "string"},
            },
            "required": ["zone", "audience_segment"],
        },
    },
    {
        "name": "calculate_pricing",
        "description": "Calculate total and per-screen cost for a set of inventory slots over a number of weeks.",
        "input_schema": {
            "type": "object",
            "properties": {
                "slots": {"type": "array", "items": {"type": "object"}},
                "weeks": {"type": "integer"},
            },
            "required": ["slots", "weeks"],
        },
    },
    {
        "name": "search_compliance",
        "description": "Search brand/creative compliance rules, SOPs, and past-campaign case studies for guidance relevant to a query. Every claim in the final proposal touching compliance or brand guidance must cite a doc_id returned here.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "k": {"type": "integer", "default": 3},
            },
            "required": ["query"],
        },
    },
]


def build_dispatch_table(
    inventory, audience, pricing, retriever
) -> dict[str, Callable[[dict], object]]:
    return {
        "check_inventory": lambda args: inventory.check_availability(**args),
        "get_audience_data": lambda args: audience.get_dwell_and_impressions(**args),
        "calculate_pricing": lambda args: pricing.calculate(**args),
        "search_compliance": lambda args: retriever.search(**args),
    }
