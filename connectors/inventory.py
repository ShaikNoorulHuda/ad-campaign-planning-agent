"""Synthetic screen/slot inventory connector.

Swap point: implement InventoryConnector with a class backed by a real
inventory/ad-serving API, maintaining the same interface.
"""

import random
from dataclasses import dataclass
from typing import Protocol

from connectors.errors import ConnectorError

CHANNELS = ["Roadside", "Rail", "Mall", "Airport"]

_BASE_WEEKLY_RATE_GBP = {
    "Roadside": 1800.0,
    "Rail": 2600.0,
    "Mall": 2200.0,
    "Airport": 4200.0,
}

_SCREENS_PER_CHANNEL = {
    "Roadside": 6,
    "Rail": 4,
    "Mall": 5,
    "Airport": 3,
}


@dataclass(frozen=True)
class Slot:
    channel: str
    zone: str
    screen_id: str
    weekly_rate_gbp: float
    available_weeks: list[int]


class InventoryConnector(Protocol):
    """Protocol for inventory connector implementations.

    Any connector should implement check_availability() to enable type-checking
    against this interface and easy swapping between implementations.
    """

    def check_availability(
        self, zone: str, weeks: int, channels: list[str] | None = None
    ) -> list[Slot]: ...


class SyntheticInventoryConnector:
    def __init__(self, seed: int = 42):
        self._seed = seed

    def check_availability(
        self, zone: str, weeks: int, channels: list[str] | None = None
    ) -> list[Slot]:
        target_channels = channels or CHANNELS
        # Validate all requested channels are known
        unknown = sorted(set(target_channels) - set(CHANNELS))
        if unknown:
            raise ConnectorError(f"unknown channel(s): {unknown}")
        rng = random.Random(f"{self._seed}:{zone}")
        slots: list[Slot] = []
        for channel in target_channels:
            base_rate = _BASE_WEEKLY_RATE_GBP[channel]
            for i in range(_SCREENS_PER_CHANNEL[channel]):
                rate_jitter = rng.uniform(0.9, 1.15)
                availability = [w for w in range(1, weeks + 1) if rng.random() > 0.1]
                if not availability:
                    continue
                slots.append(
                    Slot(
                        channel=channel,
                        zone=zone,
                        screen_id=f"{channel[:2].upper()}-{zone[:2].upper()}-{i:02d}",
                        weekly_rate_gbp=round(base_rate * rate_jitter, 2),
                        available_weeks=availability,
                    )
                )
        return slots
