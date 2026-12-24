"""Load exported ProtocolPilot CSV files into Delta tables governed by Unity Catalog.

Run this as a Databricks job or notebook cell on a cluster that has Spark and
Unity Catalog enabled. It expects the files written by:

    python backend/scripts/export_analytics.py

First upload the CSV folder (`backend/storage/analytics`) to a Unity Catalog
Volume, DBFS, or cloud storage path, then pass that path with --input.

Example:
    python load_unity_catalog.py --catalog main --schema protocolpilot \
        --input /Volumes/main/protocolpilot/landing/analytics
"""

from __future__ import annotations

import argparse

from pyspark.sql import SparkSession

TABLES = {
    "protocols": "protocols.csv",
    "rules": "rules.csv",
    "screenings": "screenings.csv",
    "reviews": "reviews.csv",
    "audit_events": "audit_events.csv",
    "evaluation_metrics": "evaluation_metrics.csv",
}

# Simple column comments help analysts understand each table in the catalog.
TABLE_COMMENTS = {
    "protocols": "Synthetic trial protocols and their active version.",
    "rules": "Eligibility, visit, endpoint, safety, and data rules with citations.",
    "screenings": "Synthetic patient screening results per protocol version.",
    "reviews": "Human review queue and decisions.",
    "audit_events": "Append-only audit trail for every action.",
    "evaluation_metrics": "Latest extraction accuracy, latency, cost, and test metrics.",
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Load ProtocolPilot CSV files into Unity Catalog Delta tables.")
    parser.add_argument("--catalog", default="main", help="Unity Catalog catalog name.")
    parser.add_argument("--schema", default="protocolpilot", help="Schema name to create and use.")
    parser.add_argument("--input", required=True, help="Folder with the exported CSV files.")
    args = parser.parse_args()

    spark = SparkSession.builder.appName("protocolpilot-unity-catalog-load").getOrCreate()
    catalog = args.catalog.replace("`", "")
    schema = args.schema.replace("`", "")
    input_dir = args.input.rstrip("/")

    spark.sql(f"CREATE CATALOG IF NOT EXISTS `{catalog}`")
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS `{catalog}`.`{schema}`")
    spark.sql(f"USE CATALOG `{catalog}`")
    spark.sql(f"USE SCHEMA `{schema}`")

    for table, filename in TABLES.items():
        path = f"{input_dir}/{filename}"
        frame = (
            spark.read.option("header", "true")
            .option("inferSchema", "true")
            .option("multiLine", "true")
            .option("escape", '"')
            .csv(path)
        )
        full_name = f"`{catalog}`.`{schema}`.`{table}`"
        (
            frame.write.mode("overwrite")
            .format("delta")
            .option("overwriteSchema", "true")
            .saveAsTable(full_name)
        )
        spark.sql(f"ALTER TABLE {full_name} SET TBLPROPERTIES ('comment' = '{TABLE_COMMENTS[table]}')")
        print(f"Loaded {frame.count()} rows into {full_name}")

    # A small view for dashboards: latest metric values in one row per metric.
    spark.sql(
        f"""
        CREATE OR REPLACE VIEW `{catalog}`.`{schema}`.`evaluation_latest` AS
        SELECT metric, TRY_CAST(value AS DOUBLE) AS value
        FROM `{catalog}`.`{schema}`.`evaluation_metrics`
        """
    )
    print("Unity Catalog load complete. All data is synthetic.")


if __name__ == "__main__":
    main()
