"""Generates synthetic raw DOOH audience events (one row per screen "sighting").

This stands in for a real event stream (screen sensors / people-counting
cameras). Output feeds aggregate_audience.py.
"""

import numpy as np
import pandas as pd

ZONES = ["Zone X", "Zone Y", "Zone Z"]
CHANNELS = ["Roadside", "Rail", "Mall", "Airport"]
SEGMENTS = ["commuters", "shoppers", "travellers", "students"]

_DWELL_BASE_SECONDS = {"Roadside": 8.0, "Rail": 25.0, "Mall": 45.0, "Airport": 60.0}


def generate_synthetic_events(n_events: int, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    zones = rng.choice(ZONES, size=n_events)
    channels = rng.choice(CHANNELS, size=n_events)
    segments = rng.choice(SEGMENTS, size=n_events)
    dwell = np.array([_DWELL_BASE_SECONDS[c] for c in channels]) * rng.uniform(
        0.5, 1.8, size=n_events
    )
    impressions = rng.integers(1, 5, size=n_events)
    dates = rng.choice(
        pd.date_range("2026-06-01", "2026-06-30").strftime("%Y-%m-%d"), size=n_events
    )
    return pd.DataFrame(
        {
            "zone": zones,
            "channel": channels,
            "audience_segment": segments,
            "dwell_seconds": np.round(dwell, 2),
            "impression_count": impressions,
            "event_date": dates,
        }
    )


if __name__ == "__main__":
    import os

    df = generate_synthetic_events(n_events=50_000, seed=42)
    os.makedirs("data/raw_events", exist_ok=True)
    df.to_parquet("data/raw_events/events.parquet", index=False)
    print(f"wrote {len(df)} rows to data/raw_events/events.parquet")
