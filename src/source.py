"""Fetch immutable monthly archives and validate the snapshot before Spark reads it."""

import csv
import hashlib
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile

from .common import DATA, ROOT

BASE = "https://divvy-tripdata.s3.amazonaws.com"
COLUMNS = [
    "ride_id",
    "rideable_type",
    "started_at",
    "ended_at",
    "start_station_name",
    "start_station_id",
    "end_station_name",
    "end_station_id",
    "start_lat",
    "start_lng",
    "end_lat",
    "end_lng",
    "member_casual",
]
MANIFEST = ROOT / "sources.csv"
MONTHS = [f"{y}{m:02d}" for y in [2023, 2024] for m in range(1, 13)]


def checksum(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(month, expected=None):
    name = f"{month}-divvy-tripdata"
    url = f"{BASE}/{name}.zip"
    archive = DATA / "source" / f"{name}.zip"
    raw = DATA / "bronze" / f"{name}.csv"
    for path in [archive, raw]:
        path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(4):
        try:
            if not archive.exists() or attempt:
                temp = archive.with_suffix(".part")
                with urlopen(url, timeout=90) as stream, temp.open("wb") as writer:
                    shutil.copyfileobj(stream, writer, 1024 * 1024)
                # Check the central directory before accepting a download.
                with ZipFile(temp):
                    pass
                temp.replace(archive)
            digest = checksum(archive)
            if expected and digest != expected:
                raise ValueError(
                    f"{month}: ZIP differs from sources.csv. Check the upstream file."
                )
            with ZipFile(archive) as z:
                files = [
                    f
                    for f in z.namelist()
                    if Path(f).name == raw.name and "__MACOSX" not in f
                ]
                if len(files) != 1:
                    raise ValueError(
                        f"{month}: unexpected CSV file list {z.namelist()}"
                    )
                csv_file = raw.with_suffix(".part")
                with z.open(files[0]) as src, csv_file.open("wb") as output:
                    shutil.copyfileobj(src, output, 1024 * 1024)
                with csv_file.open(encoding="utf-8-sig", newline="") as f:
                    if next(csv.reader(f)) != COLUMNS:
                        raise ValueError(f"{name}: input schema changed")
                csv_file.replace(raw)
            return {
                "month": month,
                "url": url,
                "sha256": digest,
                "zip_bytes": archive.stat().st_size,
                "csv_bytes": raw.stat().st_size,
            }
        except (OSError, BadZipFile):
            if attempt == 3:
                raise
            time.sleep(2**attempt)


def prepare():
    expected = {}
    if MANIFEST.is_file():
        with MANIFEST.open(encoding="utf-8", newline="") as f:
            expected = {r["month"]: r["sha256"] for r in csv.DictReader(f)}
        if sorted(expected) != MONTHS:
            raise ValueError("Incomplete sources.csv")
    with ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(lambda m: fetch(m, expected.get(m)), MONTHS))
    if not expected:
        with MANIFEST.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(records)
    return records


if __name__ == "__main__":
    print(len(prepare()), "verified months")
