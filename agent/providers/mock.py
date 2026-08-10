"""Deterministic mock LLM provider — a rule-based tool-selection policy
engine, not a canned transcript. Given the conversation so far, decides
which tool to call next purely from which tool results already appear in
`messages`, including the over-budget replanning branch — so the default
zero-API-key demo exercises the same code path a real LLM would take.
"""

import json
import re

from agent.providers.base import LLMProvider, ProviderResponse, ToolCall

_SEGMENTS = ["commuters", "shoppers", "travellers", "students"]


class MockProvider(LLMProvider):
    def chat(
        self, messages: list[dict], tools: list[dict], system: str | None = None
    ) -> ProviderResponse:
        brief = self._extract_brief(messages)
        calls = self._tool_results_so_far(messages)
        call_id = f"call_{sum(len(v) for v in calls.values()) + 1}"

        if "check_inventory" not in calls:
            return self._request(
                call_id, "check_inventory", {"zone": brief["zone"], "weeks": brief["weeks"]}
            )

        if "get_audience_data" not in calls:
            return self._request(
                call_id,
                "get_audience_data",
                {"zone": brief["zone"], "audience_segment": brief["audience_segment"]},
            )

        pricing_calls = calls.get("calculate_pricing", [])
        if not pricing_calls:
            slots = self._pick_slots(calls["check_inventory"][-1])
            return self._request(
                call_id, "calculate_pricing", {"slots": slots, "weeks": brief["weeks"]}
            )

        last_pricing = pricing_calls[-1]
        over_budget = last_pricing.get("total_gbp", 0) > brief["budget_gbp"]
        if over_budget and len(pricing_calls) < 2:
            slots = self._drop_most_expensive_channel(
                self._pick_slots(calls["check_inventory"][-1]), last_pricing.get("breakdown", [])
            )
            return self._request(
                call_id, "calculate_pricing", {"slots": slots, "weeks": brief["weeks"]}
            )

        if "search_compliance" not in calls:
            query = (
                f"{brief['audience_segment']} campaign brand compliance and booking "
                f"guidance for {brief['zone']}"
            )
            return self._request(call_id, "search_compliance", {"query": query, "k": 3})

        return ProviderResponse(
            text=self._draft_proposal(brief, calls), tool_calls=[], stop_reason="end_turn"
        )

    def _request(self, call_id: str, name: str, arguments: dict) -> ProviderResponse:
        return ProviderResponse(
            text=None,
            tool_calls=[ToolCall(id=call_id, name=name, arguments=arguments)],
            stop_reason="tool_use",
        )

    def _extract_brief(self, messages: list[dict]) -> dict:
        text = messages[0]["content"] if messages else ""
        zone_match = re.search(r"Zone\s+([A-Za-z0-9]+)", text)
        weeks_match = re.search(r"(\d+)[\s-]*week", text, re.IGNORECASE)
        budget_match = re.search(r"£\s?([\d,]+)\s?(k)?", text, re.IGNORECASE)
        segment = next((s for s in _SEGMENTS if s in text.lower()), "commuters")

        budget_gbp = 50000.0
        if budget_match:
            raw = budget_match.group(1).replace(",", "")
            budget_gbp = float(raw) * (1000 if budget_match.group(2) else 1)

        return {
            "zone": f"Zone {zone_match.group(1)}" if zone_match else "Zone X",
            "weeks": int(weeks_match.group(1)) if weeks_match else 4,
            "budget_gbp": budget_gbp,
            "audience_segment": segment,
        }

    def _tool_results_so_far(self, messages: list[dict]) -> dict[str, list[dict]]:
        calls: dict[str, list[dict]] = {}
        for message in messages:
            if message.get("role") != "tool":
                continue
            payload = json.loads(message["content"])
            if isinstance(payload, dict) and "error" in payload:
                continue  # failed calls don't count as satisfied — mock will retry
            calls.setdefault(message["name"], []).append(payload)
        return calls

    def _pick_slots(self, inventory_result: list[dict]) -> list[dict]:
        by_channel: dict[str, dict] = {}
        for slot in inventory_result:
            current = by_channel.get(slot["channel"])
            if current is None or slot["weekly_rate_gbp"] < current["weekly_rate_gbp"]:
                by_channel[slot["channel"]] = slot
        return list(by_channel.values())

    def _drop_most_expensive_channel(
        self, slots: list[dict], pricing_breakdown: list[dict]
    ) -> list[dict]:
        cost_by_channel = {}
        for entry in pricing_breakdown:
            cost_by_channel[entry["channel"]] = (
                cost_by_channel.get(entry["channel"], 0) + entry["cost_gbp"]
            )
        if not cost_by_channel:
            return slots[:-1] if len(slots) > 1 else slots
        most_expensive_channel = max(cost_by_channel, key=cost_by_channel.get)
        return [s for s in slots if s["channel"] != most_expensive_channel]

    def _draft_proposal(self, brief: dict, calls: dict) -> str:
        pricing = calls["calculate_pricing"][-1]
        audience = calls["get_audience_data"][-1]
        compliance = calls["search_compliance"][-1]
        replanned = len(calls["calculate_pricing"]) > 1

        lines = [
            f"## Campaign Proposal — {brief['zone']}, {brief['weeks']} weeks, "
            f"{brief['audience_segment']} audience",
            "",
            f"**Budget**: £{brief['budget_gbp']:,.0f} | **Estimated cost**: £{pricing['total_gbp']:,.0f}",
            "",
        ]
        if replanned:
            if pricing["total_gbp"] <= brief["budget_gbp"]:
                lines += [
                    "The initial channel mix exceeded budget, so one channel was dropped and "
                    "pricing was recalculated to fit within the stated budget.",
                    "",
                ]
            else:
                overage_gbp = pricing["total_gbp"] - brief["budget_gbp"]
                lines += [
                    f"The initial channel mix exceeded budget by £{overage_gbp:,.0f}. "
                    f"One channel was trimmed, but the revised mix still exceeds budget by £{overage_gbp:,.0f} — "
                    "consider reducing weeks, targeting a smaller zone, or adjusting the budget.",
                    "",
                ]
        lines.append("**Channels booked:**")
        for entry in pricing["breakdown"]:
            lines.append(
                f"- {entry['channel']} ({entry['screen_id']}): {entry['weeks_booked']} weeks, "
                f"£{entry['cost_gbp']:,.0f}"
            )
        lines += ["", "**Audience fit:**"]
        for row in audience["by_channel"]:
            lines.append(
                f"- {row['channel']}: avg dwell {row['avg_dwell_seconds']}s, "
                f"{row['total_impressions']:,} impressions"
            )
        lines += ["", "**Compliance & guidance:**"]
        for doc in compliance:
            # Citation trails the claim text (not "[doc-id] Title: ...") so
            # guardrails.grounding's sentence splitter — which intentionally
            # treats "] <Capital>" as a sentence boundary — doesn't strand a
            # citation on its own "sentence" away from the claim it supports.
            # Whitespace is normalized before truncating: source markdown in
            # knowledge/docs/ can wrap mid-sentence, embedding a literal
            # newline in doc["text"]; a naive [:140] slice can land past
            # that newline and leave it inside the bullet, which the
            # grounding checker's (correct) newline-aware sentence splitter
            # would then treat as a sentence boundary — stranding the claim
            # from its own citation on the very next line.
            snippet = " ".join(doc["text"].split())[:140]
            lines.append(f"- {doc['title']}: {snippet}... [{doc['doc_id']}]")
        return "\n".join(lines)
