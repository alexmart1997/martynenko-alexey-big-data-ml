"""Build the monthly lake and a dense city-wide time series on one Spark node."""

import json
import os
import re
from time import perf_counter

import pandas as pd
from pyspark import StorageLevel
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql import types as T

from .common import DATA, HOURLY, OUT, ROOT, START, STOP, write_json
from .source import COLUMNS, MONTHS, prepare
from .stages import render_jobs

SILVER = DATA / "silver"
TYPES = {
    "start_lat": T.DoubleType(),
    "start_lng": T.DoubleType(),
    "end_lat": T.DoubleType(),
    "end_lng": T.DoubleType(),
}
# Timestamps arrive in two text formats. Parse them explicitly after CSV decoding.
SCHEMA = T.StructType([T.StructField(c, TYPES.get(c, T.StringType())) for c in COLUMNS])


def session():
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    if not os.environ.get("JAVA_HOME"):
        try:
            from jdk4py import JAVA_HOME

            os.environ["JAVA_HOME"] = str(JAVA_HOME)
        except ImportError:
            pass  # Spark will look for a system JDK on PATH.
    events = ROOT / ".work" / "events"
    events.mkdir(parents=True, exist_ok=True)
    return (
        SparkSession.builder.master("local[6]")
        .appName("ChicagoBikeDemand")
        .config("spark.driver.memory", "5g")
        .config("spark.sql.shuffle.partitions", "48")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.files.maxPartitionBytes", str(48 * 1024**2))
        .config("spark.ui.enabled", "false")
        .config("spark.eventLog.enabled", "true")
        .config("spark.eventLog.compress", "false")
        .config("spark.eventLog.dir", events.as_uri())
        .config("spark.ui.showConsoleProgress", "false")
        .getOrCreate()
    )


def read_rows(spark, paths):
    frame = (
        spark.read.schema(SCHEMA)
        .option("header", True)
        .option("escape", '"')
        .option("enforceSchema", False)
        .option("mode", "FAILFAST")
        .csv(paths)
    )
    # UTC here keeps the printed local clock labels fixed across machines.
    # No offset conversion is applied to the Chicago wall-clock values.
    started = F.try_to_timestamp("started_at", F.lit("yyyy-MM-dd HH:mm:ss[.SSSSSS]"))
    return frame.select(
        "ride_id",
        "rideable_type",
        started.alias("started_at"),
        "start_station_id",
        "member_casual",
    )


def clean(rows):
    valid = (
        F.col("ride_id").rlike("^[A-Fa-f0-9]{16}$")
        & (F.col("started_at") >= START)
        & (F.col("started_at") < STOP)
    )
    bike = F.col("rideable_type").isin("classic_bike", "electric_bike", "docked_bike")
    return rows.withColumn(
        "reason",
        F.when(~F.coalesce(valid, F.lit(False)), "invalid")
        .when(bike, "bike")
        .otherwise("other"),
    )


def deduplicate(checked):
    # Stable tie-break for repeated ids, independent of shuffle order.
    record = F.struct(
        "started_at", "rideable_type", "start_station_id", "member_casual"
    )
    return (
        checked.where("reason = 'bike'")
        .groupBy("ride_id")
        .agg(F.min(record).alias("trip"))
        .select("ride_id", "trip.*")
        .withColumn("month", F.date_format("started_at", "yyyyMM"))
    )


def to_grid(counts):
    clock = pd.date_range(START, STOP, freq="h", inclusive="left", name="timestamp")
    sparse = counts.set_index(pd.to_datetime(counts["timestamp"]))["actual"]
    if not sparse.index.is_unique or not sparse.index.isin(clock).all():
        raise ValueError("Duplicate or invalid time slot")
    grid = sparse.reindex(clock, fill_value=0)
    if (grid.resample("D").sum() <= 0).any():
        raise ValueError(
            "Missing a complete day. Check the source before imputing zeroes."
        )
    return grid.rename("actual")


def build(spark, stats):
    paths = [str(DATA / "bronze" / f"{m}-divvy-tripdata.csv") for m in MONTHS]
    checked = clean(read_rows(spark, paths)).persist(StorageLevel.MEMORY_AND_DISK)
    profile = checked.groupBy("reason", "rideable_type").count().collect()
    stats["types"] = [r.asDict() for r in sorted(profile, key=lambda r: str(r))]
    stats["raw_rows"] = sum(r["count"] for r in profile)
    for key in ("invalid", "bike", "other"):
        stats[key] = sum(r["count"] for r in profile if r.reason == key)
    print("Input:", stats["types"], flush=True)
    trips = deduplicate(checked)
    (
        trips.repartition(48, "month")
        .write.mode("overwrite")
        .partitionBy("month")
        .option("compression", "zstd")
        .parquet(str(SILVER))
    )
    checked.unpersist(blocking=True)
    files = sorted(SILVER.glob("month=*/*.parquet"))
    if sorted({p.parent.name[6:] for p in files}) != MONTHS:
        raise ValueError("Missing monthly partition")
    stats["parquet_bytes"] = sum(p.stat().st_size for p in files)
    stats["parquet_files"] = len(files)
    # Re-read what was actually saved. Only needed columns enter the cache.
    reduced = (
        spark.read.parquet(str(SILVER))
        .select("month", "started_at", "start_station_id")
        .persist(StorageLevel.MEMORY_AND_DISK)
    )
    summary = (
        reduced.groupBy("month")
        .agg(
            F.count("*").alias("rides"),
            F.count(F.when(F.col("start_station_id").isNull(), 1)).alias(
                "no_station_id"
            ),
        )
        .orderBy("month")
    )
    per_month = pd.DataFrame(r.asDict() for r in summary.collect())
    per_month.to_csv(OUT / "monthly.csv", index=False)
    stats["bike_rows"] = int(per_month.rides.sum())
    stats["duplicates"] = stats["bike"] - stats["bike_rows"]
    stats["no_station_id"] = int(per_month.no_station_id.sum())
    hourly = (
        reduced.groupBy(F.date_trunc("hour", "started_at").alias("slot"))
        .agg(F.count("*").alias("actual"))
        .select(
            F.date_format("slot", "yyyy-MM-dd HH:mm:ss").alias("timestamp"), "actual"
        )
    )
    series = to_grid(pd.DataFrame(r.asDict() for r in hourly.collect()))
    plan = hourly._jdf.queryExecution().executedPlan().toString()
    plan = re.sub(
        r"file:[^\]\s,]*?/silver", "file:./data/silver", plan.replace(str(ROOT), ".")
    )
    (OUT / "spark_plan.txt").write_text(plan, encoding="utf-8")
    reduced.unpersist(blocking=True)
    if series.sum() != stats["bike_rows"]:
        raise ValueError("Trip totals do not match")
    stats.update(hours=len(series), zero_hours=int((series == 0).sum()))
    HOURLY.parent.mkdir(parents=True, exist_ok=True)
    series.to_csv(HOURLY, date_format="%Y-%m-%d %H:%M:%S")


def event_summary(app_id):
    # Export only stage counters and edges. Raw logs contain host and JVM metadata.
    stages = []
    jobs = []
    ended = False
    with (ROOT / ".work" / "events" / app_id).open(encoding="utf-8") as f:
        for line in f:
            event = json.loads(line)
            if event["Event"] == "SparkListenerJobStart":
                jobs.append((event["Job ID"], event["Stage Infos"]))
            if event["Event"] == "SparkListenerStageCompleted":
                info = event["Stage Info"]
                stages.append(
                    {
                        "stage": info["Stage ID"],
                        "parents": info["Parent IDs"],
                        "tasks": info["Number of Tasks"],
                        "ms": info["Completion Time"] - info["Submission Time"],
                    }
                )
            if event["Event"] == "SparkListenerApplicationEnd":
                ended = True
    render_jobs(jobs, stages)
    write_json(OUT / "stages.json", stages)
    return {
        "stages": len(stages),
        "tasks": sum(x["tasks"] for x in stages),
        "spark_stopped": ended,
    }


def main():
    OUT.mkdir(exist_ok=True)
    sources = prepare()
    stats = {key: sum(r[key] for r in sources) for key in ("zip_bytes", "csv_bytes")}
    start = perf_counter()
    spark = session()
    app_id = spark.sparkContext.applicationId
    stats.update(spark=spark.version, master=spark.sparkContext.master)
    try:
        build(spark, stats)
    finally:
        spark.stop()
    stats["spark_seconds"] = round(perf_counter() - start, 3)
    stats.update(event_summary(app_id))
    write_json(OUT / "etl.json", stats)
    print(stats)


if __name__ == "__main__":
    main()
