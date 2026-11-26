"""Build preliminary local-calendar yellow-taxi airport counts with source lineage."""
from __future__ import annotations

import calendar
import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "data" / "validation" / "tlc_files.json"
OUT = ROOT / "data" / "processed" / "tlc_airport_daily.parquet"
LINEAGE = ROOT / "data" / "processed" / "tlc_airport_daily_by_partition.parquet"
AUDIT = ROOT / "data" / "validation" / "tlc_target_build.json"
AIRPORTS = {132: "JFK", 138: "LGA"}


def date_month(day: date):
    return day.strftime("%Y-%m")


def previous_month(day: date):
    return (day.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")


def coverage_and_count(day: date, direction: str, verified: set[str], observed_count: int | None):
    required = {date_month(day)}
    if direction == "dropoff" and day.day == 1:
        required.add(previous_month(day))
    coverage = "complete" if required <= verified else "partial" if required & verified else "unavailable"
    count = observed_count if observed_count is not None else 0 if coverage == "complete" else None
    return required, coverage, count


def aggregate_file(connection, path: Path, month: str):
    year, mon = map(int, month.split("-"))
    first = f"{year:04d}-{mon:02d}-01"
    last = f"{year:04d}-{mon:02d}-{calendar.monthrange(year, mon)[1]:02d} 23:59:59.999999"
    sql = f"""
    WITH valid AS (
      SELECT tpep_pickup_datetime AS pu_time, tpep_dropoff_datetime AS do_time,
             PULocationID AS pu_zone, DOLocationID AS do_zone
      FROM read_parquet('{path.as_posix()}')
      WHERE tpep_pickup_datetime BETWEEN TIMESTAMP '{first}' AND TIMESTAMP '{last}'
        AND tpep_dropoff_datetime >= tpep_pickup_datetime
        AND tpep_dropoff_datetime <= tpep_pickup_datetime + INTERVAL '24 hours'
    ), directional AS (
      SELECT CAST(pu_time AS DATE) AS service_date, pu_zone AS airport_zone_id,
             'pickup' AS direction FROM valid WHERE pu_zone IN (132,138)
      UNION ALL
      SELECT CAST(do_time AS DATE) AS service_date, do_zone AS airport_zone_id,
             'dropoff' AS direction FROM valid WHERE do_zone IN (132,138)
    )
    SELECT service_date, airport_zone_id, direction, COUNT(*) AS recorded_yellow_taxi_trips
    FROM directional
    WHERE service_date BETWEEN DATE '2022-01-01' AND DATE '2025-12-31'
    GROUP BY 1,2,3
    """
    return connection.execute(sql).fetchall()


def write_rows(path, rows, schema):
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), path, compression="zstd")


def main():
    records = json.loads(REGISTRY.read_text(encoding="utf-8"))["records"]
    verified = {month for month, info in records.items() if info["status"] == "verified"}
    con = duckdb.connect()
    con.execute("SET threads=4")
    per_partition = []
    for month in sorted(verified):
        path = ROOT / records[month]["local_path"]
        for day, zone, direction, count in aggregate_file(con, path, month):
            per_partition.append({"service_date": day, "airport_zone_id": int(zone),
                                  "airport": AIRPORTS[int(zone)], "direction": direction,
                                  "recorded_yellow_taxi_trips": int(count), "source_partition": month,
                                  "source_category": "yellow"})
    lineage_schema = pa.schema([("service_date", pa.date32()), ("airport_zone_id", pa.int32()),
                                ("airport", pa.string()), ("direction", pa.string()),
                                ("recorded_yellow_taxi_trips", pa.int64()),
                                ("source_partition", pa.string()), ("source_category", pa.string())])
    write_rows(LINEAGE, per_partition, lineage_schema)
    counts = defaultdict(int)
    sources = defaultdict(set)
    for row in per_partition:
        key = (row["service_date"], row["airport_zone_id"], row["direction"])
        counts[key] += row["recorded_yellow_taxi_trips"]
        sources[key].add(row["source_partition"])
    daily = []
    day = date(2022, 1, 1)
    while day <= date(2025, 12, 31):
        for zone, airport in AIRPORTS.items():
            for direction in ("pickup", "dropoff"):
                key = (day, zone, direction)
                required, coverage, count = coverage_and_count(day, direction, verified, counts.get(key))
                daily.append({"service_date": day, "airport_zone_id": zone, "airport": airport,
                              "direction": direction, "recorded_yellow_taxi_trips": count,
                              "source_partitions": ",".join(sorted(sources.get(key, set()))),
                              "required_source_partitions": ",".join(sorted(required)),
                              "source_category": "yellow", "coverage_status": coverage,
                              "quality_flag": "local_wall_clock_assumed; duration_le_24h; pickup_in_partition"})
        day += timedelta(days=1)
    daily_schema = pa.schema([("service_date", pa.date32()), ("airport_zone_id", pa.int32()),
                              ("airport", pa.string()), ("direction", pa.string()),
                              ("recorded_yellow_taxi_trips", pa.int64()),
                              ("source_partitions", pa.string()), ("required_source_partitions", pa.string()),
                              ("source_category", pa.string()), ("coverage_status", pa.string()),
                              ("quality_flag", pa.string())])
    write_rows(OUT, daily, daily_schema)
    summary = {"verified_months": sorted(verified), "target_rows": len(daily),
               "lineage_rows": len(per_partition),
               "coverage_rows": {status: sum(r["coverage_status"] == status for r in daily)
                                 for status in ("complete", "partial", "unavailable")},
               "zero_count_rows": sum(r["recorded_yellow_taxi_trips"] == 0 for r in daily
                                      if r["recorded_yellow_taxi_trips"] is not None),
               "null_count_rows": sum(r["recorded_yellow_taxi_trips"] is None for r in daily)}
    AUDIT.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
