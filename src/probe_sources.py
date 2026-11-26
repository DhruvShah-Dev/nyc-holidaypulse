"""Small, read-only official-source probes for the Phase 1 audit."""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "validation" / "source_probe.json"
S = requests.Session()
S.headers["User-Agent"] = "NYC-HolidayPulse/phase1-source-audit"


def get(url, params=None):
    response = S.get(url, params=params, timeout=35)
    response.raise_for_status()
    return response


def main():
    evidence = {"checked_at_utc": datetime.now(timezone.utc).isoformat(), "probes": {}}
    for dataset_id in ("wujg-7c2s", "5wq4-mkjj"):
        item = {}
        try:
            metadata = get(f"https://data.ny.gov/api/views/{dataset_id}.json").json()
            item.update(name=metadata["name"], rows_updated_at=metadata.get("rowsUpdatedAt"),
                        columns={c["fieldName"]: c["dataTypeName"] for c in metadata["columns"]
                                 if not c["fieldName"].startswith(":")},
                        attachments=[a.get("name") for a in metadata.get("metadata", {}).get("attachments", [])])
            for label, params in {
                "latest": {"$select": "transit_timestamp,station_complex_id,station_complex,transit_mode,ridership,transfers", "$order": "transit_timestamp DESC", "$limit": 1},
                "sample_2025": {"$select": "transit_timestamp,station_complex_id,station_complex,transit_mode,payment_method,fare_class_category,ridership,transfers,latitude,longitude", "$where": "transit_timestamp between '2025-01-02T12:00:00' and '2025-01-02T12:59:59' AND borough='Manhattan'", "$limit": 3},
            }.items():
                try:
                    item[label] = get(f"https://data.ny.gov/resource/{dataset_id}.json", params).json()
                except Exception as exc:
                    item[label] = {"error": str(exc)}
        except Exception as exc:
            item["error"] = str(exc)
        evidence["probes"][dataset_id] = item

    for dataset_id, day in (("wujg-7c2s", "2024-12-19"), ("5wq4-mkjj", "2025-12-18")):
        try:
            params = {"$select": "distinct station_complex_id,station_complex,latitude,longitude",
                      "$where": f"transit_timestamp between '{day}T12:00:00' and '{day}T12:59:59' AND borough='Manhattan' AND transit_mode='subway' AND (station_complex like '%Times Sq%' OR station_complex like '%34 St-Herald%' OR station_complex like '%47-50 Sts%' OR station_complex like '%Grand Central%')",
                      "$limit": 50}
            evidence["probes"][dataset_id]["holiday_station_candidates"] = get(
                f"https://data.ny.gov/resource/{dataset_id}.json", params).json()
        except Exception as exc:
            evidence["probes"][dataset_id]["holiday_station_candidates"] = {"error": str(exc)}

    try:
        params = {"$select": "date_trunc_ymd(transit_timestamp) as day, station_complex_id, sum(ridership) as entries",
                  "$where": "transit_timestamp between '2025-01-02T00:00:00' and '2025-01-02T23:59:59' AND station_complex_id='164' AND transit_mode='subway'",
                  "$group": "day,station_complex_id", "$limit": 5}
        evidence["probes"]["mta_station_day_api"] = get(
            "https://data.ny.gov/resource/5wq4-mkjj.json", params).json()
    except Exception as exc:
        evidence["probes"]["mta_station_day_api"] = {"error": str(exc)}

    try:
        url = "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv"
        rows = list(csv.DictReader(io.StringIO(get(url).text)))
        evidence["probes"]["taxi_zones"] = {"url": url, "columns": list(rows[0]),
            "airport_rows": [r for r in rows if "JFK" in r["Zone"] or "LaGuardia" in r["Zone"]], "row_count": len(rows)}
    except Exception as exc:
        evidence["probes"]["taxi_zones"] = {"error": str(exc)}

    for station in ("USW00094789", "USW00014732", "USW00094728"):
        try:
            url = "https://www.ncei.noaa.gov/access/services/data/v1"
            params = {"dataset": "daily-summaries", "stations": station, "startDate": "2025-12-24",
                      "endDate": "2025-12-25", "dataTypes": "TMAX,TMIN,PRCP,SNOW,AWND", "format": "json", "units": "standard"}
            response = get(url, params)
            evidence["probes"][station] = {"url": response.url, "sample": response.json()}
        except Exception as exc:
            evidence["probes"][station] = {"error": str(exc)}

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(OUT)
    for key, value in evidence["probes"].items():
        if isinstance(value, dict):
            summary = value.get("latest", value.get("airport_rows", value.get("sample", "")))
            status = "error" if "error" in value else "ok"
        else:
            summary, status = value, "ok"
        print(key, status, str(summary)[:250])


if __name__ == "__main__":
    main()
