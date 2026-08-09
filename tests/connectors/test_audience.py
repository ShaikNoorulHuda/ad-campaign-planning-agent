import pandas as pd
import pytest

from connectors.audience import SyntheticAudienceConnector
from connectors.errors import ConnectorError


@pytest.fixture
def parquet_path(tmp_path):
    df = pd.DataFrame(
        {
            "zone": ["Zone X", "Zone X"],
            "channel": ["Rail", "Roadside"],
            "audience_segment": ["commuters", "commuters"],
            "avg_dwell_seconds": [25.0, 8.0],
            "total_impressions": [10000, 6000],
        }
    )
    path = str(tmp_path / "aggregated.parquet")
    df.to_parquet(path, index=False)
    return path


def test_returns_by_channel_breakdown(parquet_path):
    conn = SyntheticAudienceConnector(parquet_path)
    result = conn.get_dwell_and_impressions(zone="Zone X", audience_segment="commuters")
    assert result["zone"] == "Zone X"
    channels = {row["channel"] for row in result["by_channel"]}
    assert channels == {"Rail", "Roadside"}


def test_missing_file_raises_connector_error(tmp_path):
    conn = SyntheticAudienceConnector(str(tmp_path / "nope.parquet"))
    with pytest.raises(ConnectorError):
        conn.get_dwell_and_impressions(zone="Zone X", audience_segment="commuters")


def test_no_matching_rows_raises_connector_error(parquet_path):
    conn = SyntheticAudienceConnector(parquet_path)
    with pytest.raises(ConnectorError):
        conn.get_dwell_and_impressions(zone="Zone Nowhere", audience_segment="commuters")
