import pandas as pd
import pytest
from pyspark.sql import SparkSession

from data_pipeline.aggregate_audience import run_aggregation


@pytest.fixture(scope="module")
def spark():
    session = (
        SparkSession.builder.master("local[1]")
        .appName("campaign-copilot-tests")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    yield session
    session.stop()


def test_aggregates_dwell_and_impressions(spark, tmp_path):
    raw = pd.DataFrame(
        {
            "zone": ["Zone X", "Zone X", "Zone X"],
            "channel": ["Rail", "Rail", "Roadside"],
            "audience_segment": ["commuters", "commuters", "commuters"],
            "dwell_seconds": [20.0, 30.0, 10.0],
            "impression_count": [2, 3, 1],
            "event_date": ["2026-06-01", "2026-06-02", "2026-06-01"],
        }
    )
    raw_path = str(tmp_path / "raw.parquet")
    out_path = str(tmp_path / "agg.parquet")
    raw.to_parquet(raw_path, index=False)

    run_aggregation(spark, raw_path, out_path)

    result = pd.read_parquet(out_path).sort_values("channel").reset_index(drop=True)
    assert len(result) == 2
    rail_row = result[result["channel"] == "Rail"].iloc[0]
    assert rail_row["avg_dwell_seconds"] == pytest.approx(25.0)
    assert rail_row["total_impressions"] == 5
