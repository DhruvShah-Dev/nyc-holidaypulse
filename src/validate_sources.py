"""Compute source-level quality and coverage evidence without loading full TLC rows."""
from __future__ import annotations

import calendar
import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
TLCR = ROOT / "data" / "validation" / "tlc_files.json"
MTAR = ROOT / "data" / "validation" / "mta_queries.json"
OUT = ROOT / "data" / "validation" / "source_validation.json"
PILOT = {"2022-02", "2023-12", "2024-11", "2025-12"}


def tlc_metrics(con, month, info):
    path = ROOT / info["local_path"]
    year, mon = map(int, month.split("-"))
    first = f"{year:04d}-{mon:02d}-01"
    end = f"{year:04d}-{mon:02d}-{calendar.monthrange(year, mon)[1]:02d} 23:59:59.999999"
    sql = f"""
    SELECT COUNT(*) AS rows,
      COUNT(*) FILTER (WHERE PULocationID=132) AS jfk_pickups_raw,
      COUNT(*) FILTER (WHERE DOLocationID=132) AS jfk_dropoffs_raw,
      COUNT(*) FILTER (WHERE PULocationID=138) AS lga_pickups_raw,
      COUNT(*) FILTER (WHERE DOLocationID=138) AS lga_dropoffs_raw,
      COUNT(*) FILTER (WHERE PULocationID IN (132,138) AND DOLocationID IN (132,138)) AS both_airport_endpoint,
      COUNT(*) FILTER (WHERE PULocationID=DOLocationID AND PULocationID IN (132,138)) AS same_airport_zone,
      COUNT(*) FILTER (WHERE PULocationID IS NULL OR PULocationID NOT BETWEEN 1 AND 265) AS invalid_pickup_zone,
      COUNT(*) FILTER (WHERE DOLocationID IS NULL OR DOLocationID NOT BETWEEN 1 AND 265) AS invalid_dropoff_zone,
      COUNT(*) FILTER (WHERE tpep_pickup_datetime IS NULL) AS null_pickup_time,
      COUNT(*) FILTER (WHERE tpep_dropoff_datetime IS NULL) AS null_dropoff_time,
      COUNT(*) FILTER (WHERE tpep_pickup_datetime > tpep_dropoff_datetime) AS inverted_time,
      COUNT(*) FILTER (WHERE tpep_dropoff_datetime > tpep_pickup_datetime + INTERVAL '24 hours') AS over_24h,
      COUNT(*) FILTER (WHERE tpep_pickup_datetime NOT BETWEEN TIMESTAMP '{first}' AND TIMESTAMP '{end}') AS pickup_outside_partition,
      COUNT(*) FILTER (WHERE tpep_pickup_datetime NOT BETWEEN TIMESTAMP '{first}' AND TIMESTAMP '{end}' AND (PULocationID IN (132,138) OR DOLocationID IN (132,138))) AS airport_pickup_outside_partition,
      MIN(tpep_pickup_datetime) AS min_pickup_time,
      MAX(tpep_pickup_datetime) AS max_pickup_time
    FROM read_parquet('{path.as_posix()}')
    """
    row = con.execute(sql).fetchone()
    names = [x[0] for x in con.description]
    result = {key: value.isoformat() if hasattr(value, "isoformat") else value for key, value in zip(names, row)}
    result["schema_types"] = {x[0]: x[1] for x in con.execute(
        f"DESCRIBE SELECT * FROM read_parquet('{path.as_posix()}')").fetchall()}
    if month in PILOT:
        # Exact duplicate candidate check on a stable core-field tuple. Same values
        # may still represent distinct trips; no universal trip ID is published.
        result["duplicate_core_tuple_candidates"] = con.execute(f"""
          SELECT COUNT(*) - COUNT(DISTINCT hash(tpep_pickup_datetime,tpep_dropoff_datetime,
                 PULocationID,DOLocationID,trip_distance,total_amount,VendorID))
          FROM read_parquet('{path.as_posix()}')
        """).fetchone()[0]
    return result


def mta_metrics(con):
    path = ROOT / "data" / "processed" / "mta_station_daily.parquet"
    if not path.exists():
        return {"status": "not_built"}
    rows = con.execute(f"SELECT service_date,station_complex_id,estimated_entries,source_dataset_id FROM read_parquet('{path.as_posix()}')").fetchall()
    keys = [(r[0], r[1]) for r in rows]
    missing = {}
    for station in ("225", "607", "610", "611"):
        actual = {day for day, sid, *_ in rows if sid == station}
        cursor = date(2022, 1, 1)
        gaps = []
        while cursor <= date(2025, 12, 31):
            if cursor not in actual:
                gaps.append(cursor.isoformat())
            cursor += timedelta(days=1)
        missing[station] = gaps
    return {"status": "verified", "station_days": len(rows), "duplicate_keys": len(keys) - len(set(keys)),
            "negative_entries": sum(r[2] < 0 for r in rows), "missing_dates_by_station": missing,
            "boundary_dates": {sid: {"2024-12-31": any(r[0] == date(2024, 12, 31) and r[1] == sid for r in rows),
                                      "2025-01-01": any(r[0] == date(2025, 1, 1) and r[1] == sid for r in rows)}
                               for sid in ("225", "607", "610", "611")}}


def main():
    tlc = json.loads(TLCR.read_text(encoding="utf-8"))["records"]
    con = duckdb.connect()
    con.execute("SET threads=4")
    metrics = {month: tlc_metrics(con, month, info) for month, info in sorted(tlc.items())
               if info["status"] == "verified"}
    output = {"tlc": metrics, "mta": mta_metrics(con)}
    OUT.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps({"tlc_files_checked": len(metrics),
                      "tlc_rows": sum(x["rows"] for x in metrics.values()),
                      "mta_station_days": output["mta"].get("station_days"),
                      "tlc_airport_outside_partitions": sum(x["airport_pickup_outside_partition"] for x in metrics.values()),
                      "tlc_inverted_times": sum(x["inverted_time"] for x in metrics.values())}, indent=2))


if __name__ == "__main__":
    main()
