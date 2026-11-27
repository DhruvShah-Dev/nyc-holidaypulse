"""Read-only, bounded Phase 11A probes of official TLC and MTA sources."""
from __future__ import annotations

import io
import hashlib
import json
import struct
from datetime import datetime, timezone
from pathlib import Path

import pyarrow.parquet as pq
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/validation/phase11a_source_probe.json"
S = requests.Session()
S.headers.update({"User-Agent": "NYC-HolidayPulse/Phase11A source audit"})
S.mount("https://", HTTPAdapter(max_retries=Retry(total=3, backoff_factor=1,
    status_forcelist=(429, 500, 502, 503, 504))))


def tlc(month: str) -> dict:
    url = f"https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2026-{month}.parquet"
    record = {"month": f"2026-{month}", "url": url}
    try:
        head = S.head(url, timeout=35, allow_redirects=True)
        record.update({"head_status": head.status_code, "content_length": head.headers.get("Content-Length"),
                       "last_modified": head.headers.get("Last-Modified"), "etag": head.headers.get("ETag"),
                       "accept_ranges": head.headers.get("Accept-Ranges")})
        if head.status_code != 200 or not head.headers.get("Content-Length"):
            return record
        size = int(head.headers["Content-Length"])
        # Download only the footer and metadata (usually tens of KB), never row groups.
        tail = S.get(url, headers={"Range": f"bytes={size-8}-{size-1}"}, timeout=35)
        record["footer_range_status"] = tail.status_code
        if tail.status_code != 206 or len(tail.content) != 8 or tail.content[4:] != b"PAR1":
            return record
        metadata_len = struct.unpack("<I", tail.content[:4])[0]
        if metadata_len > 2_000_000:
            record["metadata_error"] = "metadata larger than bounded probe"
            return record
        start = size - 8 - metadata_len
        response = S.get(url, headers={"Range": f"bytes={start}-{size-9}"}, timeout=35)
        record["metadata_range_status"] = response.status_code
        if response.status_code == 206 and len(response.content) == metadata_len:
            synthetic = b"PAR1" + response.content + tail.content
            metadata = pq.read_metadata(io.BytesIO(synthetic))
            record["row_count"] = metadata.num_rows
            record["row_groups"] = metadata.num_row_groups
            record["schema"] = str(metadata.schema)
            record["metadata_bytes"] = metadata_len + 8
    except Exception as exc:
        record["error"] = str(exc)
    return record


def mta_query(params: dict) -> dict:
    response = S.get("https://data.ny.gov/resource/5wq4-mkjj.json", params=params, timeout=75)
    response.raise_for_status()
    return {"query_url": response.url, "response_sha256": hashlib.sha256(response.content).hexdigest(),
            "rows": response.json()}


def main() -> None:
    result = {"retrieved_at_utc": datetime.now(timezone.utc).isoformat(), "tlc": [], "mta": {}}
    for month in range(1, 10):
        result["tlc"].append(tlc(f"{month:02d}"))
    meta = S.get("https://data.ny.gov/api/views/5wq4-mkjj.json", timeout=35)
    meta.raise_for_status()
    view = meta.json()
    result["mta"]["metadata"] = {"rowsUpdatedAt": view.get("rowsUpdatedAt"),
        "viewLastModified": view.get("viewLastModified"), "columns": [
            {"fieldName": c.get("fieldName"), "dataTypeName": c.get("dataTypeName")}
            for c in view.get("columns", []) if c.get("fieldName") and not c["fieldName"].startswith(":")]}
    result["mta"]["max_timestamp"] = mta_query({"$select": "max(transit_timestamp) as max_timestamp,count(*) as row_count"})
    ids = "('225','607','610','611')"
    where = f"transit_mode='subway' AND station_complex_id in {ids} AND transit_timestamp >= '2026-11-15T00:00:00'"
    result["mta"]["daily_hour_profile"] = mta_query({
        "$select": "date_trunc_ymd(transit_timestamp) as service_date,station_complex_id,count(*) as source_rows,count(distinct transit_timestamp) as observed_hours,sum(ridership) as estimated_entries,min(transit_timestamp) as first_hour,max(transit_timestamp) as last_hour",
        "$where": where, "$group": "service_date,station_complex_id", "$order": "service_date,station_complex_id", "$limit": 5000})
    result["mta"]["latest_by_station"] = mta_query({
        "$select": "station_complex_id,max(transit_timestamp) as latest_hour,count(*) as rows_since_nov15",
        "$where": where, "$group": "station_complex_id", "$order": "station_complex_id"})
    result["mta"]["metadata_by_station"] = mta_query({
        "$select": "station_complex_id,station_complex,latitude,longitude,count(*) as source_rows",
        "$where": where, "$group": "station_complex_id,station_complex,latitude,longitude", "$order": "station_complex_id,source_rows DESC", "$limit": 100})
    result["mta"]["duplicates"] = mta_query({
        "$select": "station_complex_id,transit_timestamp,payment_method,fare_class_category,transit_mode,count(*) as duplicate_rows",
        "$where": where, "$group": "station_complex_id,transit_timestamp,payment_method,fare_class_category,transit_mode",
        "$having": "count(*) > 1", "$limit": 1000})
    result["retrieved_complete_at_utc"] = datetime.now(timezone.utc).isoformat()
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({"path": str(OUT), "retrieved_complete_at_utc": result["retrieved_complete_at_utc"],
      "tlc": [{k: r.get(k) for k in ("month", "head_status", "content_length", "row_count", "metadata_error", "error")} for r in result["tlc"]],
      "mta_max": result["mta"]["max_timestamp"]["rows"],
      "mta_daily_rows": len(result["mta"]["daily_hour_profile"]["rows"])}, indent=2))


if __name__ == "__main__":
    main()
