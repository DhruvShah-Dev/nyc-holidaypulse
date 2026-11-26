"""Merge verified Phase 2 download records into the source manifest."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "source_manifest.json"


def main():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    tlc = json.loads((ROOT / "data" / "validation" / "tlc_files.json").read_text(encoding="utf-8"))["records"]
    mta = json.loads((ROOT / "data" / "validation" / "mta_queries.json").read_text(encoding="utf-8"))["queries"]
    predictors = json.loads((ROOT / "data" / "validation" / "predictor_samples.json").read_text(encoding="utf-8"))
    data["scope"] = "Phase 2 original TLC yellow files, MTA station-day API responses, one BTS sample ZIP, and NOAA samples"
    data["phase2_artifacts"] = {
        "tlc_yellow_files": [{key: item[key] for key in ("month", "url", "local_path", "bytes", "sha256",
                              "row_count", "downloaded_at_utc", "last_modified_http", "etag")}
                             for item in sorted(tlc.values(), key=lambda x: x["month"]) if item["status"] == "verified"],
        "mta_station_day_queries": [{key: item[key] for key in ("month", "dataset_id", "endpoint", "params",
                                      "local_path", "sha256", "rows", "retrieved_at_utc")}
                                    for item in mta if item["status"] == "verified"],
        "bts_sample": {key: predictors["bts"][key] for key in ("url", "local_path", "bytes", "sha256", "total_rows")},
        "noaa_sample_evidence": "data/validation/predictor_samples.json",
    }
    for source in data["sources"]:
        if source["id"] == "tlc_trips":
            source.update(status="48_yellow_files_downloaded_and_parquet_verified",
                          latest_observation_verified="2025-12 source month; actual timestamp range in source_validation.json",
                          programmatic_access="official monthly Parquet files downloaded successfully")
        elif source["id"].startswith("mta_hourly"):
            source["status"] = "48_months_of_selected_station_day_aggregates_verified"
        elif source["id"] == "bts_ontime":
            source["status"] = "one_2024_11_reporting_carrier_zip_sample_verified"
            source["sample_check"] = "2024-11 ZIP inspected: 575404 national flight rows and JFK/LGA origin/destination records"
        elif source["id"] == "noaa_daily":
            source["status"] = "three_station_2022_and_2025_holiday_samples_verified"
            source["sample_check"] = "four Dec 2022 and four Dec 2025 daily rows for each of three stations"
    MANIFEST.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"manifest updated: {len(data['phase2_artifacts']['tlc_yellow_files'])} TLC files")


if __name__ == "__main__":
    main()
