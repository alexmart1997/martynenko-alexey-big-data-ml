"""Spark integration test on six fixture rows, including invalid times and repetitions."""

import csv

from src.etl import clean, deduplicate, read_rows, session
from src.source import COLUMNS


def test_etl(tmp_path):
    spark = session()
    try:
        source = tmp_path / "fixture.csv"
        with source.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=COLUMNS)
            writer.writeheader()
            for i, kind, start in [
                (1, "classic_bike", "2024-01-05 11:12:12"),
                (1, "classic_bike", "2024-01-05 11:12:11.456"),
                (2, "electric_bike", "2024-06-07 22:00:00"),
                (3, "electric_scooter", "2024-06-07 22:00:00"),
                (4, "docked_bike", "2022-01-01 01:00:00"),
                (5, "classic_bike", "bad"),
            ]:
                writer.writerow(
                    {"ride_id": f"{i:016X}", "rideable_type": kind, "started_at": start}
                )
        checked = clean(read_rows(spark, [str(source)]))
        assert {
            r.reason: r["count"] for r in checked.groupBy("reason").count().collect()
        } == {"bike": 3, "invalid": 2, "other": 1}
        trips = deduplicate(checked).selectExpr(
            "month", "CAST(started_at AS STRING) AS stamp"
        )
        assert sorted(tuple(row) for row in trips.collect()) == [
            ("202401", "2024-01-05 11:12:11.456"),
            ("202406", "2024-06-07 22:00:00"),
        ]
    finally:
        spark.stop()
