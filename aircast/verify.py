"""verify.py — prove a clone is complete without re-running the pipeline.

It reads data/output/run_report.json, then checks that every promised table
exists, is readable, has the recorded number of rows, and that the main CSV
still matches the SHA-256 recorded when it was written.
"""

from __future__ import annotations

import hashlib
import json

import pandas as pd

from .errors import ValidationError
from .settings import OUTPUT_DIR


def _sha256(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(*, quiet: bool = False) -> dict:
    """Return a short verification summary; raise ValidationError on any gap."""
    say = (lambda *args: None) if quiet else print
    report_path = OUTPUT_DIR / "run_report.json"
    if not report_path.exists():
        raise ValidationError("No run_report.json. Run: python -m aircast run")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    expected = report["row_counts"]

    checks = []
    for name, row_count in expected.items():
        csv_path = OUTPUT_DIR / f"{name}.csv"
        if not csv_path.exists():
            raise ValidationError(f"Missing output table: {csv_path}")
        actual = len(pd.read_csv(csv_path))
        if actual != row_count:
            raise ValidationError(
                f"{name}.csv has {actual} rows, run_report.json says {row_count}"
            )
        checks.append((name, actual))

    daily = OUTPUT_DIR / "daily_conditions.csv"
    if _sha256(daily) != report["sha256_daily_conditions_csv"]:
        raise ValidationError("daily_conditions.csv changed since the run report was written")

    say(f"OK — {len(checks)} outputs verified, SHA-256 matches")
    for name, row_count in checks:
        say(f"  {name:22s} {row_count:>7,} rows")
    say(f"  generated {report['generated_at_utc']}")
    return {"tables": len(checks), "generated_at_utc": report["generated_at_utc"]}
