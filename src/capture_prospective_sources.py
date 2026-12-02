"""Probe official feeds, capture newly available bytes, and record attempted acquisition."""
import argparse
import contextlib
import json
import sys
import time

import requests

import phase11b_sources as legacy
from prospective_pipeline import BASE, NY, iso, now, write_new


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true", help="capture newly accessible TLC/MTA data")
    parser.add_argument("--year", type=int, help="annual source namespace; defaults to current New York year")
    args = parser.parse_args()
    year = args.year or now().astimezone(NY).year
    legacy.configure_year(year)
    started = time.perf_counter()
    result = {"status": "probe", "attempted_at_utc": iso(now()), "download_requested": args.download,
              "tlc": {}, "mta": {}, "source_urls": [], "errors": []}
    session = requests.Session()
    session.headers["User-Agent"] = "NYC-HolidayPulse prospective research capture"
    legacy.MANIFEST = legacy.RAW / "tlc_manifest.json"
    existing = legacy.existing().get("tlc", {})
    available = []
    for month in range(1, 13):
        key = f"{year}-{month:02d}"
        if key in existing and existing[key].get("status") == "verified":
            continue
        url = legacy.TLC_URL.format(month)
        result["source_urls"].append(url)
        try:
            response = session.head(url, timeout=30)
            result["tlc"][key] = {"http_status": response.status_code, "checked_at_utc": iso(now()),
                "content_length": response.headers.get("Content-Length"),
                "publisher_last_modified_http": response.headers.get("Last-Modified")}
            if response.status_code == 200 and response.headers.get("Content-Length"):
                available.append(month)
        except requests.RequestException as exc:
            result["tlc"][key] = {"error": type(exc).__name__, "checked_at_utc": iso(now())}
            result["errors"].append("TLC " + key + ": " + type(exc).__name__)
    if args.download and available:
        try:
            legacy.acquire_tlc(available)
        except Exception as exc:
            result["errors"].append("TLC capture: " + str(exc))
    legacy.MANIFEST = legacy.RAW / "mta_manifest.json"
    try:
        old_metadata = legacy.existing().get("mta_metadata", {})
        before = old_metadata.get("latest_observed_timestamp")
        before_updated = old_metadata.get("publisher_rows_updated_at")
        legacy.refresh_mta_metadata()
        new_metadata = legacy.existing()["mta_metadata"]
        after = new_metadata["latest_observed_timestamp"]
        result["mta"] = {"latest_observed_before": before, "latest_observed_now": after,
                         "publisher_rows_updated_before": before_updated,
                         "publisher_rows_updated_now": new_metadata.get("publisher_rows_updated_at"),
                         "publisher_metadata_separate": True}
        if args.download and (before is None or after > before or before_updated != new_metadata.get("publisher_rows_updated_at")):
            legacy.acquire_mta(force_refresh=True)
    except Exception as exc:
        result["errors"].append("MTA probe/capture: " + str(exc))
    result["elapsed_seconds"] = round(time.perf_counter() - started, 3)
    result["status"] = "completed" if not result["errors"] else "completed_with_errors"
    result["source_year"] = year
    path = BASE / "acquisition" / (now().strftime("%Y%m%dT%H%M%S%fZ") + ".json")
    write_new(path, result)
    result["audit_path"] = str(path)
    return result


if __name__ == "__main__":
    with contextlib.redirect_stdout(sys.stderr):
        result = main()
    print(json.dumps(result, indent=2))
