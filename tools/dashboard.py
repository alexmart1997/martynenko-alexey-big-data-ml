"""Собрать автономный HTML из почасовых предсказаний для Чикаго."""

import argparse
import csv
import json
import math
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
START = datetime(2024, 11, 1)
END = datetime(2025, 1, 1)
FIELDS = ["timestamp", "actual", "prediction", "lag_168", "mean_4w"]


def load_predictions(source: Path) -> list:
    """Проверить непрерывность местных часовых слотов и числовые поля."""
    rows = []
    expected = START
    with source.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != FIELDS:
            raise ValueError(f"Ожидаются столбцы {', '.join(FIELDS)}")
        for row in reader:
            if row["timestamp"] != str(expected):
                raise ValueError(
                    f"Строка {reader.line_num}. Ожидается метка {expected}"
                )
            values = [float(row[name]) for name in FIELDS[1:]]
            if not all(math.isfinite(x) and x >= 0 for x in values):
                raise ValueError(
                    f"Строка {reader.line_num}. Некорректное число стартов"
                )
            if not (values[0].is_integer() and values[2].is_integer()):
                raise ValueError(
                    f"Строка {reader.line_num}. Факт и лаг должны быть целыми"
                )
            rows.append([int(x) if x.is_integer() else x for x in values])
            expected += timedelta(hours=1)
    if expected != END:
        raise ValueError("Нужны все 1 464 слота ноября и декабря 2024 года")
    return rows


def build_dashboard(source: Path, output: Path) -> None:
    rows = load_predictions(source)
    template = (
        Path(__file__).with_name("dashboard_template.html").read_text(encoding="utf-8")
    )
    data = json.dumps(rows, separators=(",", ":"), allow_nan=False)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(template.replace("__PREDICTIONS__", data), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", type=Path, default=ROOT / "artifacts" / "predictions.csv"
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "deliverables" / "dashboard.html"
    )
    args = parser.parse_args()
    build_dashboard(args.input, args.output)
    print(f"Дашборд сохранён в {args.output}")
