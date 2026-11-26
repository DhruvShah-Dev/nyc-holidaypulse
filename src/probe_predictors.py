"""Small official NOAA and BTS samples for Phase 2 source validation."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "bts"
OUT = ROOT / "data" / "validation" / "predictor_samples.json"
BTS_URL = "https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2024_11.zip"
STATIONS = {"JFK": "USW00094789", "LGA": "USW00014732", "CENTRAL_PARK": "USW00094728"}


def noaa():
    result = {}
    for label, station in STATIONS.items():
        samples = []
        for year in (2022, 2025):
            params = {"dataset": "daily-summaries", "stations": station,
                      "startDate": f"{year}-12-23", "endDate": f"{year}-12-26",
                      "dataTypes": "TMAX,TMIN,PRCP,SNOW,AWND", "format": "json", "units": "standard"}
            response = requests.get("https://www.ncei.noaa.gov/access/services/data/v1", params=params, timeout=40)
            response.raise_for_status()
            samples.append({"url": response.url, "rows": response.json()})
        result[label] = {"station": station, "samples": samples}
    return result


def bts():
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / "reporting_carrier_2024_11.zip"
    if not path.exists():
        with requests.get(BTS_URL, stream=True, timeout=(20, 120)) as response:
            response.raise_for_status()
            with path.open("wb") as handle:
                for chunk in response.iter_content(4 * 1024 * 1024):
                    if chunk:
                        handle.write(chunk)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    with zipfile.ZipFile(path) as archive:
        csv_name = next(name for name in archive.namelist() if name.lower().endswith(".csv"))
        with archive.open(csv_name) as file:
            reader = csv.DictReader(io.TextIOWrapper(file, encoding="utf-8-sig", errors="replace"))
            fields = reader.fieldnames
            sample = []
            counts = {"JFK_origin": 0, "JFK_dest": 0, "LGA_origin": 0, "LGA_dest": 0}
            total = 0
            for row in reader:
                total += 1
                for airport in ("JFK", "LGA"):
                    if row.get("Origin") == airport:
                        counts[f"{airport}_origin"] += 1
                    if row.get("Dest") == airport:
                        counts[f"{airport}_dest"] += 1
                if len(sample) < 6 and (row.get("Origin") in ("JFK", "LGA") or row.get("Dest") in ("JFK", "LGA")):
                    sample.append({key: row.get(key) for key in ("FlightDate", "Origin", "Dest", "CRSArrTime",
                                 "ArrTime", "Cancelled", "Diverted", "ArrDelay", "Flights")})
    return {"url": BTS_URL, "local_path": str(path.relative_to(ROOT)), "bytes": path.stat().st_size,
            "sha256": digest, "csv_name": csv_name, "fields": fields,
            "total_rows": total, "airport_row_counts": counts, "sample_rows": sample}


def main():
    evidence = {"checked_at_utc": datetime.now(timezone.utc).isoformat(), "noaa": noaa(), "bts": bts()}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(json.dumps({"noaa_rows": {k: sum(len(x["rows"]) for x in v["samples"]) for k,v in evidence["noaa"].items()},
                      "bts_rows": evidence["bts"]["total_rows"], "bts_airport_rows": evidence["bts"]["airport_row_counts"]}, indent=2))


if __name__ == "__main__":
    main()
