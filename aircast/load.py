"""load.py — write the pipeline's outputs in formats a downstream tool can use.

The dashboard never re-runs the transformations: it reads these CSVs. That
separation is the "Load" in ETL and it is what makes the visualization honest
-- what you see on screen is exactly the file on disk.

CSV is the primary exchange format (human-readable, opens anywhere). Parquet
is written too when pyarrow is installed, because downstream analytics wants
typed columns; a missing optional dependency downgrades gracefully instead of
breaking the run.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from .settings import OUTPUT_DIR, SOURCE_URLS


def sha256(path: Path) -> str:
    """Fingerprint of an output, recorded in run_report.json for reproducibility."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_table(table: pd.DataFrame, name: str, folder: Path = OUTPUT_DIR) -> Path:
    """Write one table as CSV and, if possible, Parquet."""
    folder.mkdir(parents=True, exist_ok=True)
    csv_path = folder / f"{name}.csv"
    table.to_csv(csv_path, index=False)
    try:
        table.to_parquet(folder / f"{name}.parquet", index=False)
    except ImportError:
        pass  # pyarrow is optional; CSV is the contract
    return csv_path


def write_outputs(tables: dict[str, pd.DataFrame], report: dict) -> dict:
    """Write every table, then a run report with counts and a fingerprint."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    paths = {name: write_table(table, name) for name, table in tables.items()}

    payload = {
        "project": "aircast",
        "generated_at_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "date_window": report.get("date_window"),
        "cities": report.get("cities"),
        "source_urls": SOURCE_URLS,
        "acquisition": report.get("acquisition"),
        "row_counts": {name: int(len(table)) for name, table in tables.items()},
        "validation": report.get("validation"),
        "rules": report.get("rules"),
        "sha256_daily_conditions_csv": sha256(paths["daily_conditions"]),
    }
    report_path = OUTPUT_DIR / "run_report.json"
    report_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {"paths": paths, "report": payload, "report_path": report_path}
