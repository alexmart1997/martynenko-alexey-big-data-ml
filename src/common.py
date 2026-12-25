"""Shared paths. Resolve paths against the checkout, not the caller's directory."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "artifacts"
HOURLY = DATA / "gold" / "hourly.csv"
START = "2023-01-01"
VALID = "2024-09-01"
TEST = "2024-11-01"
STOP = "2025-01-01"


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
