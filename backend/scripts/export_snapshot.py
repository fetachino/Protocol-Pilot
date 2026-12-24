"""Build the frontend offline snapshot from a fresh seeded database.

The snapshot is only a fallback for the public static site when the live API
cannot be reached. It is read-only and uses synthetic data only.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent
OUTPUT_PATH = REPO_DIR / "frontend" / "src" / "lib" / "snapshot.json"


def build_snapshot() -> dict:
    temp_dir = Path(tempfile.mkdtemp(prefix="protocolpilot_snapshot_"))
    os.environ["DATABASE_URL"] = f"sqlite:///{(temp_dir / 'snapshot.db').as_posix()}"
    os.environ["STORAGE_DIR"] = str(temp_dir / "storage")
    os.environ["AUTO_SEED"] = "false"
    os.environ["LLM_PROVIDER"] = "offline"
    os.environ.pop("REDIS_URL", None)

    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    from fastapi.testclient import TestClient

    from app.main import app

    try:
        with TestClient(app) as client:
            reset = client.post("/api/demo/reset")
            reset.raise_for_status()

            dashboard = client.get("/api/dashboard").json()
            protocols = client.get("/api/protocols").json()["protocols"]
            details = {}
            reviews = {}
            audit = {}
            for protocol in protocols:
                pid = protocol["id"]
                details[str(pid)] = client.get(f"/api/protocols/{pid}").json()
                reviews[str(pid)] = client.get(f"/api/protocols/{pid}/reviews?status=all").json()["reviews"]
                audit[str(pid)] = client.get(f"/api/protocols/{pid}/audit?limit=200").json()["events"]

            return {
                "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                "dashboard": dashboard,
                "health": client.get("/health").json(),
                "agents": client.get("/api/agents").json(),
                "metrics": client.get("/api/metrics").json(),
                "evaluation": client.get("/api/evaluation").json(),
                "protocols": protocols,
                "details": details,
                "reviews": reviews,
                "audit": audit,
            }
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def main() -> None:
    snapshot = build_snapshot()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT_PATH} with {len(snapshot['protocols'])} protocols")


if __name__ == "__main__":
    main()
