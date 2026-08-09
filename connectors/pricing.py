"""Rate-card style pricing connector.

Swap point: implement PricingConnectorProtocol with a class backed by a real
rate-card/billing service client, maintaining the same interface.
"""

from typing import Protocol


class PricingConnectorProtocol(Protocol):
    """Protocol for pricing connector implementations.

    Any connector should implement calculate() to enable type-checking
    against this interface and easy swapping between implementations.
    """

    def calculate(self, slots: list[dict], weeks: int) -> dict: ...


class PricingConnector:
    def calculate(self, slots: list[dict], weeks: int) -> dict:
        breakdown = []
        total = 0.0
        for slot in slots:
            weeks_booked = min(weeks, len(slot["available_weeks"]))
            cost = round(slot["weekly_rate_gbp"] * weeks_booked, 2)
            total += cost
            breakdown.append(
                {
                    "screen_id": slot["screen_id"],
                    "channel": slot["channel"],
                    "weeks_booked": weeks_booked,
                    "cost_gbp": cost,
                }
            )
        return {"total_gbp": round(total, 2), "breakdown": breakdown}
