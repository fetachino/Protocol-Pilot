"""Export the current database to CSV files for Databricks or a warehouse.

Usage (from the backend folder):

    python scripts/export_analytics.py
    python scripts/export_analytics.py --out storage/analytics

If the database is empty and AUTO_SEED is on, the demo seed runs first.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.db import SessionLocal, init_db  # noqa: E402
from app.models import Protocol  # noqa: E402
from app.services.analytics import export_analytics  # noqa: E402
from app.services.seed import seed_demo_data  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Export protocol data to CSV files.")
    parser.add_argument("--out", default="storage/analytics", help="Output folder, relative to the backend folder.")
    args = parser.parse_args()

    settings = get_settings()
    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = BACKEND_DIR / out_dir

    init_db()
    with SessionLocal() as db:
        if db.query(Protocol).count() == 0 and settings.auto_seed:
            seed_demo_data(db)
        result = export_analytics(db, out_dir)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
