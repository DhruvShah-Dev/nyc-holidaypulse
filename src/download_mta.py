"""Fetch four MTA station-complex daily aggregates from official Socrata APIs."""
from __future__ import annotations

import argparse
import calendar
import hashlib
import json
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "mta"
OUT = ROOT / "data" / "processed" / "mta_station_daily.parquet"
REGISTRY = ROOT / "data" / "validation" / "mta_queries.json"
REFERENCE = ROOT / "data" / "validation" / "mta_station_reference.json"
IDS = ("225", "607", "610", "611")
NAMES = {"225": "47-50 Sts-Rockefeller Ctr", "607": "34 St-Herald Sq",
         "610": "Grand Central-42 St", "611": "Times Sq-42 St / Port Authority"}
LOG = logging.getLogger("download_mta")


def query(month: str):
    year, mon = map(int, month.split("-"))
    next_year, next_mon = (year + 1, 1) if mon == 12 else (year, mon + 1)
    dataset = "wujg-7c2s" if year < 2025 else "5wq4-mkjj"
    endpoint = f"https://data.ny.gov/resource/{dataset}.json"
    params = {
        "$select": "date_trunc_ymd(transit_timestamp) as service_date,station_complex_id,sum(ridership) as entries,count(*) as source_rows",
        "$where": f"transit_timestamp >= '{year:04d}-{mon:02d}-01T00:00:00' AND transit_timestamp < '{next_year:04d}-{next_mon:02d}-01T00:00:00' AND transit_mode='subway' AND station_complex_id in ('225','607','610','611')",
        "$group": "service_date,station_complex_id", "$order": "service_date,station_complex_id", "$limit": 1000,
    }
    path = RAW / dataset / f"station_daily_{month}.json"
    if path.exists():
        body = path.read_bytes()
        rows = json.loads(body)
        if len(rows) <= 1000:
            return {"month": month, "dataset_id": dataset, "endpoint": endpoint, "params": params,
                    "local_path": str(path.relative_to(ROOT)), "sha256": hashlib.sha256(body).hexdigest(),
                    "rows": len(rows), "status": "verified", "retrieved_at_utc": None}
    for attempt in range(4):
        try:
            response = requests.get(endpoint, params=params, timeout=75, headers={"User-Agent": "NYC-HolidayPulse/2.0"})
            response.raise_for_status()
            rows = response.json()
            if not isinstance(rows, list) or len(rows) >= 1000:
                raise ValueError("unexpected or truncated API response")
            body = json.dumps(rows, indent=2).encode("utf-8")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body)
            LOG.info("%s %s rows", month, len(rows))
            return {"month": month, "dataset_id": dataset, "endpoint": endpoint, "params": params,
                    "local_path": str(path.relative_to(ROOT)), "sha256": hashlib.sha256(body).hexdigest(),
                    "rows": len(rows), "status": "verified", "retrieved_at_utc": datetime.now(timezone.utc).isoformat()}
        except Exception as exc:
            if attempt == 3:
                return {"month": month, "dataset_id": dataset, "endpoint": endpoint, "params": params,
                        "status": "error", "error": str(exc)}
            time.sleep(2 ** attempt)


def build(records):
    rows = []
    for item in records:
        if item["status"] != "verified":
            continue
        body = (ROOT / item["local_path"]).read_bytes()
        if hashlib.sha256(body).hexdigest() != item["sha256"]:
            raise ValueError(f"MTA source checksum mismatch: {item['month']}")
        for raw in json.loads(body):
            rows.append({"service_date": raw["service_date"][:10], "station_complex_id": raw["station_complex_id"],
                         "station_label": NAMES[raw["station_complex_id"]], "estimated_entries": float(raw["entries"]),
                         "source_rows": int(raw["source_rows"]), "source_dataset_id": item["dataset_id"],
                         "source_month": item["month"]})
    if not rows:
        raise ValueError("no MTA station-day rows")
    schema = pa.schema([("service_date", pa.date32()), ("station_complex_id", pa.string()),
                        ("station_label", pa.string()), ("estimated_entries", pa.float64()),
                        ("source_rows", pa.int64()), ("source_dataset_id", pa.string()),
                        ("source_month", pa.string())])
    from datetime import date
    for row in rows:
        row["service_date"] = date.fromisoformat(row["service_date"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), OUT, compression="zstd")
    return len(rows)


def write_station_reference():
    probe_path = ROOT / "data" / "validation" / "source_probe.json"
    if not probe_path.exists():
        return
    probe = json.loads(probe_path.read_text(encoding="utf-8"))["probes"]
    by_period = {}
    for dataset_id, observed_date in (("wujg-7c2s", "2024-12-19"), ("5wq4-mkjj", "2025-12-18")):
        sample = probe[dataset_id].get("holiday_station_candidates", [])
        if isinstance(sample, list):
            by_period[dataset_id] = {row["station_complex_id"]: {"observed_date": observed_date,
                "station_complex": row["station_complex"], "latitude": float(row["latitude"]),
                "longitude": float(row["longitude"])} for row in sample}
    reference = {"source": "official MTA Socrata sampled station metadata", "stations": [
        {"station_complex_id": sid, "destination_proxy": NAMES[sid],
         "samples": {dataset: values.get(sid) for dataset, values in by_period.items()}}
        for sid in IDS]}
    REFERENCE.write_text(json.dumps(reference, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--only-month", help="YYYY-MM for a small probe")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    months = [args.only_month] if args.only_month else [f"{y}-{m:02d}" for y in range(2022, 2026) for m in range(1, 13)]
    with ThreadPoolExecutor(max_workers=max(1, min(args.workers, 8))) as pool:
        futures = {pool.submit(query, month): month for month in months}
        results = [future.result() for future in as_completed(futures)]
    if REGISTRY.exists():
        previous = {item["month"]: item for item in json.loads(REGISTRY.read_text(encoding="utf-8"))["queries"]}
        for item in results:
            old = previous.get(item["month"])
            if old and old.get("sha256") == item.get("sha256") and old.get("retrieved_at_utc"):
                item["retrieved_at_utc"] = old["retrieved_at_utc"]
    REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    REGISTRY.write_text(json.dumps({"schema_version": "1.0", "selected_station_ids": IDS,
                                    "updated_at_utc": datetime.now(timezone.utc).isoformat(),
                                    "queries": sorted(results, key=lambda x: x["month"])}, indent=2), encoding="utf-8")
    count = build(results)
    write_station_reference()
    print(json.dumps({"months_verified": sum(x["status"] == "verified" for x in results),
                      "months_requested": len(results), "station_days": count,
                      "errors": [x["month"] for x in results if x["status"] != "verified"]}, indent=2))


if __name__ == "__main__":
    main()
