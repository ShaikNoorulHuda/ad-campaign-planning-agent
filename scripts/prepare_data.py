"""One-shot setup: generate synthetic events, run the PySpark aggregation
job, and ingest the knowledge base into Chroma.

Run once before first use — scripts/run.ps1 and run.sh call this
automatically if data/ looks unprepared.
"""

# chromadb must be imported before pyspark: on Windows, importing pyspark
# first poisons onnxruntime's native DLL loading for the rest of the
# process (same cross-import conflict fixed in tests/conftest.py and
# api/main.py). This script runs standalone (not via pytest), so it needs
# its own copy of the fix.
import chromadb  # noqa: F401

import os

from pyspark.sql import SparkSession

from config.settings import get_settings
from data_pipeline.aggregate_audience import run_aggregation
from data_pipeline.generate_events import generate_synthetic_events
from knowledge.ingest import ingest_all


def main() -> None:
    settings = get_settings()
    os.makedirs(os.path.join(settings.data_dir, "raw_events"), exist_ok=True)
    os.makedirs(os.path.dirname(settings.audience_parquet_path), exist_ok=True)

    print("Generating synthetic audience events...")
    events = generate_synthetic_events(n_events=50_000, seed=42)
    raw_path = os.path.join(settings.data_dir, "raw_events", "events.parquet")
    events.to_parquet(raw_path, index=False)
    print(f"  wrote {len(events)} rows to {raw_path}")

    print("Running PySpark aggregation job...")
    spark = (
        SparkSession.builder.master("local[*]").appName("campaign-copilot-prepare").getOrCreate()
    )
    run_aggregation(spark, raw_path, settings.audience_parquet_path)
    spark.stop()
    print(f"  wrote {settings.audience_parquet_path}")

    print("Ingesting knowledge base into Chroma...")
    count = ingest_all("knowledge/docs", settings.chroma_dir)
    print(f"  ingested {count} documents into {settings.chroma_dir}")

    print("\nData preparation complete.")


if __name__ == "__main__":
    main()
