"""Reads pre-aggregated audience data written by data_pipeline/aggregate_audience.py.

Swap point: implement AudienceConnector protocol with a class backed by a real
audience-data API client. Signature stays the same; the parquet read below
becomes an HTTP call.
"""

import os
from typing import Protocol

import pandas as pd

from connectors.errors import ConnectorError


class AudienceConnector(Protocol):
    """Protocol for audience connector implementations.

    Any connector should implement get_dwell_and_impressions() to enable
    type-checking against this interface and easy swapping between
    implementations.
    """

    def get_dwell_and_impressions(self, zone: str, audience_segment: str) -> dict: ...


class SyntheticAudienceConnector:
    def __init__(self, parquet_path: str):
        self._parquet_path = parquet_path

    def get_dwell_and_impressions(self, zone: str, audience_segment: str) -> dict:
        if not os.path.exists(self._parquet_path):
            raise ConnectorError(
                f"audience data not found at {self._parquet_path} — run scripts/prepare_data.py first"
            )
        df = pd.read_parquet(self._parquet_path)
        matched = df[(df["zone"] == zone) & (df["audience_segment"] == audience_segment)]
        if matched.empty:
            raise ConnectorError(
                f"no audience data for zone={zone!r} audience_segment={audience_segment!r}"
            )
        by_channel = [
            {
                "channel": row["channel"],
                "avg_dwell_seconds": round(float(row["avg_dwell_seconds"]), 2),
                "total_impressions": int(row["total_impressions"]),
            }
            for _, row in matched.iterrows()
        ]
        return {"zone": zone, "audience_segment": audience_segment, "by_channel": by_channel}
