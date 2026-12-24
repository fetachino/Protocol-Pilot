# Databricks and Unity Catalog export

The app keeps its own demo data in PostgreSQL with pgvector. For analytics,
`backend/scripts/export_analytics.py` writes flat CSV files and a manifest:

- `protocols.csv`
- `rules.csv`
- `screenings.csv`
- `reviews.csv`
- `audit_events.csv`
- `evaluation_metrics.csv`
- `manifest.json`

## Steps

1. Export locally or in a job:
   `cd backend` then `python scripts/export_analytics.py --out storage/analytics`
2. Upload the `analytics` folder to a Unity Catalog Volume, for example
   `/Volumes/main/protocolpilot/landing/analytics`, or to cloud storage that
   your cluster can read.
3. Run `load_unity_catalog.py` on a Databricks cluster with Unity Catalog:
   `python load_unity_catalog.py --catalog main --schema protocolpilot --input /Volumes/main/protocolpilot/landing/analytics`
4. The script creates Delta tables `protocols`, `rules`, `screenings`,
   `reviews`, `audit_events`, and `evaluation_metrics`, plus a view
   `evaluation_latest`.
5. Grant read access to analysts with Unity Catalog grants
   (`GRANT SELECT ON SCHEMA main.protocolpilot TO ...`). Do not load real
   patient data. This data is synthetic.

The PySpark import is only needed inside Databricks, so it is not part of the
backend requirements file.
