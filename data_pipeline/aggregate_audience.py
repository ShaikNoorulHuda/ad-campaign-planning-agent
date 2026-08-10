"""PySpark batch job: raw events -> aggregated dwell-time / impressions.

Structured to be Databricks-ready: run_aggregation takes an already-built
SparkSession and plain input/output paths, and does no local-filesystem-only
assumptions. On Databricks, the caller would pass the cluster's shared
SparkSession and DBFS/Unity Catalog paths; this function is unchanged.
"""

from pyspark.sql import SparkSession, functions as F


def run_aggregation(spark: SparkSession, raw_events_path: str, output_path: str) -> None:
    events = spark.read.parquet(raw_events_path)
    aggregated = events.groupBy("zone", "channel", "audience_segment").agg(
        F.avg("dwell_seconds").alias("avg_dwell_seconds"),
        F.sum("impression_count").alias("total_impressions"),
    )
    aggregated.write.mode("overwrite").parquet(output_path)


if __name__ == "__main__":
    session = (
        SparkSession.builder.master("local[*]").appName("campaign-copilot-aggregate").getOrCreate()
    )
    run_aggregation(session, "data/raw_events/events.parquet", "data/audience/aggregated.parquet")
    session.stop()
    print("wrote data/audience/aggregated.parquet")
