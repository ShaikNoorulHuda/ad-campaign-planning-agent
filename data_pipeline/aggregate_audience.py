"""PySpark batch job: raw events -> aggregated dwell-time / impressions.

Structured to be Databricks-ready: run_aggregation takes an already-built
SparkSession and plain input/output paths, and does no local-filesystem-only
assumptions. On Databricks, the caller would pass the cluster's shared
SparkSession and DBFS/Unity Catalog paths; this function is unchanged.
"""

from pyspark.sql import SparkSession, functions as F


def local_spark_session(
    app_name: str, master: str = "local[*]", extra_conf: dict[str, str] | None = None
) -> SparkSession:
    """Local SparkSession pinned to loopback.

    Spark otherwise builds its driver URL from the machine hostname, which is
    rejected as "Invalid Spark URL" when the hostname has an underscore (as on
    the dev machine) - pinning the driver host removes the need to export
    SPARK_LOCAL_IP in every shell.
    """
    builder = (
        SparkSession.builder.master(master)
        .appName(app_name)
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
    )
    for key, value in (extra_conf or {}).items():
        builder = builder.config(key, value)
    return builder.getOrCreate()


def run_aggregation(spark: SparkSession, raw_events_path: str, output_path: str) -> None:
    events = spark.read.parquet(raw_events_path)
    aggregated = events.groupBy("zone", "channel", "audience_segment").agg(
        F.avg("dwell_seconds").alias("avg_dwell_seconds"),
        F.sum("impression_count").alias("total_impressions"),
    )
    aggregated.write.mode("overwrite").parquet(output_path)


if __name__ == "__main__":
    session = local_spark_session("campaign-copilot-aggregate")
    run_aggregation(session, "data/raw_events/events.parquet", "data/audience/aggregated.parquet")
    session.stop()
    print("wrote data/audience/aggregated.parquet")
