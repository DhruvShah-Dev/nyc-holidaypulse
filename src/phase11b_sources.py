"""Immutable, resumable Phase 11B source capture. Run from the repository root."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import pyarrow.parquet as pq
import requests

ROOT = Path(__file__).resolve().parents[1]
YEAR = 2026
RAW = ROOT / "data/raw/2026"
MANIFEST = RAW / "retrieval_manifest.json"
TLC_URL = "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2026-{:02d}.parquet"
MTA_URL = "https://data.ny.gov/resource/5wq4-mkjj.json"
IDS = ("225", "607", "610", "611")


def configure_year(year):
    """Select an append-only annual source namespace without changing 2026 defaults."""
    global YEAR, RAW, MANIFEST, TLC_URL
    if year < 2026:
        raise ValueError("prospective source year must be 2026 or later")
    YEAR = year
    RAW = ROOT / f"data/raw/{year}"
    MANIFEST = RAW / "retrieval_manifest.json"
    TLC_URL = f"https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_{year}-{{:02d}}.parquet"


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat()


def capture_id(prefix, source, content_hash, captured_at):
    h=hashlib.sha256(f"{source}|{content_hash}|{captured_at}".encode()).hexdigest()[:20]
    return f"{prefix}-{h}"


def parquet_observed_range(meta, field):
    index = meta.schema.names.index(field)
    stats = [meta.row_group(i).column(index).statistics for i in range(meta.num_row_groups)]
    stats = [s for s in stats if s is not None and s.has_min_max]
    return [str(min(s.min for s in stats)), str(max(s.max for s in stats))] if stats else None


def save(data):
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    tmp = MANIFEST.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(tmp, MANIFEST)


def existing():
    return json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {"schema_version": "11b.1", "tlc": {}, "mta": {}}


def session():
    s = requests.Session()
    s.headers["User-Agent"] = "NYC-HolidayPulse/Phase11B research capture"
    return s


def tlc_one(month, previous):
    key = f"{YEAR}-{month:02d}"
    url = TLC_URL.format(month)
    s = session()
    head = s.head(url, timeout=45)
    head.raise_for_status()
    size = int(head.headers["Content-Length"])
    etag = head.headers.get("ETag")
    if previous and previous.get("status") == "verified" and previous.get("size_bytes") == size and previous.get("etag") == etag:
        path = ROOT / previous["local_path"]
        if path.is_file() and sha(path) == previous["sha256"]:
            return previous
    for cached in (RAW / "tlc" / key).glob(f"*/yellow_tripdata_{key}.parquet"):
        if cached.stat().st_size == size and sha(cached) == cached.parent.name:
            meta = pq.read_metadata(cached)
            schema = meta.schema.to_arrow_schema()
            captured_at=datetime.fromtimestamp(cached.stat().st_mtime,timezone.utc).isoformat()
            return {"source": "NYC TLC yellow taxi", "source_url": url, "partition": key,
                    "reporting_period": key,
                    "retrieved_at_utc": captured_at,
                    "retrieval_timestamp_basis": "filesystem_last_write_after_completed_transfer",
                    "sha256": cached.parent.name,
                    "size_bytes": size, "row_count": meta.num_rows, "row_groups": meta.num_row_groups,
                    "actual_observed_pickup_range": parquet_observed_range(meta, "tpep_pickup_datetime"),
                    "actual_observed_dropoff_range": parquet_observed_range(meta, "tpep_dropoff_datetime"),
                    "schema_fingerprint": hashlib.sha256(str(schema).encode()).hexdigest(),
                    "schema": str(schema), "publisher_last_modified_http": head.headers.get("Last-Modified"),
                    "etag": etag, "local_path": str(cached.relative_to(ROOT)).replace("\\", "/"),
                    "status": "verified", "source_snapshot_id": capture_id(f"tlc-{key}",url,cached.parent.name,captured_at)}
    stage = RAW / "tlc" / "staging" / f"yellow_tripdata_{key}.{hashlib.sha256((url+str(etag)).encode()).hexdigest()[:16]}.part"
    stage.parent.mkdir(parents=True, exist_ok=True)
    if stage.exists() and stage.stat().st_size > size:
        stage.unlink()
    for attempt in range(5):
        try:
            offset = stage.stat().st_size if stage.exists() else 0
            if offset < size:
                headers = {"Range": f"bytes={offset}-", "If-Range": etag} if offset else {}
                with s.get(url, headers=headers, stream=True, timeout=(30, 180)) as response:
                    response.raise_for_status()
                    if offset and response.status_code != 206:
                        offset = 0
                    with stage.open("ab" if offset else "wb") as out:
                        for chunk in response.iter_content(4 * 1024 * 1024):
                            if chunk:
                                out.write(chunk)
            if stage.stat().st_size != size:
                raise ValueError(f"size {stage.stat().st_size} != {size}")
            digest = sha(stage)
            meta = pq.read_metadata(stage)
            schema = meta.schema.to_arrow_schema()
            required = {"tpep_pickup_datetime", "tpep_dropoff_datetime", "PULocationID", "DOLocationID"}
            if not required <= set(schema.names):
                raise ValueError("missing target fields")
            final = RAW / "tlc" / key / digest / f"yellow_tripdata_{key}.parquet"
            final.parent.mkdir(parents=True, exist_ok=True)
            if final.exists():
                if sha(final) != digest:
                    raise ValueError("immutable object checksum mismatch")
                stage.unlink()
            else:
                os.replace(stage, final)
            captured_at=utc()
            return {"source": "NYC TLC yellow taxi", "source_url": url, "partition": key,
                    "reporting_period": key, "retrieved_at_utc": captured_at, "sha256": digest,
                    "size_bytes": size, "row_count": meta.num_rows, "row_groups": meta.num_row_groups,
                    "actual_observed_pickup_range": parquet_observed_range(meta, "tpep_pickup_datetime"),
                    "actual_observed_dropoff_range": parquet_observed_range(meta, "tpep_dropoff_datetime"),
                    "schema_fingerprint": hashlib.sha256(str(schema).encode()).hexdigest(),
                    "schema": str(schema), "publisher_last_modified_http": head.headers.get("Last-Modified"),
                    "etag": etag, "local_path": str(final.relative_to(ROOT)).replace("\\", "/"),
                    "status": "verified", "source_snapshot_id": capture_id(f"tlc-{key}",url,digest,captured_at)}
        except Exception:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)


def acquire_tlc(months=range(1, 10)):
    manifest = existing()
    prior = manifest["tlc"]
    with ThreadPoolExecutor(max_workers=5) as pool:
        jobs = {pool.submit(tlc_one, m, prior.get(f"{YEAR}-{m:02d}")): m for m in months}
        for job in as_completed(jobs):
            m = jobs[job]
            record = job.result()
            manifest["tlc"][f"{YEAR}-{m:02d}"] = record
            save(manifest)
            print(f"TLC {m:02d}: {record['row_count']:,} rows {record['sha256'][:16]}", flush=True)


def mta_request(params):
    s = session()
    for attempt in range(5):
        try:
            r = s.get(MTA_URL, params=params, timeout=120)
            r.raise_for_status()
            body = r.content
            rows = json.loads(body)
            if not isinstance(rows, list):
                raise ValueError("MTA response is not a list")
            return r.url, body, rows
        except Exception:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)


def acquire_mta(force_refresh=False):
    manifest = existing()
    refresh_mta_metadata(manifest)
    ids = "('225','607','610','611')"
    _, max_body, max_rows = mta_request({"$select": "max(transit_timestamp) as max_timestamp", "$where": f"transit_mode='subway' AND station_complex_id in {ids}"})
    latest = max_rows[0]["max_timestamp"]
    cutoff = latest[:10]
    # Month queries bound each page and allow a restart from verified cached bytes.
    from datetime import date
    end = date.fromisoformat(cutoff)
    if end.year < YEAR:
        return
    last_month = 12 if end.year > YEAR else end.month
    for month in range(1, last_month + 1):
        first = f"{YEAR}-{month:02d}-01T00:00:00"
        last = f"{YEAR}-{month+1:02d}-01T00:00:00" if month < 12 else f"{YEAR+1}-01-01T00:00:00"
        where = f"transit_timestamp >= '{first}' AND transit_timestamp < '{last}' AND transit_mode='subway' AND station_complex_id in {ids}"
        _, count_body, count_rows = mta_request({"$select": "count(*) as n", "$where": where})
        expected = int(count_rows[0]["n"])
        pages = []
        for offset in range(0, expected, 50000):
            params = {"$select": "transit_timestamp,transit_mode,station_complex_id,station_complex,borough,payment_method,fare_class_category,ridership,transfers,latitude,longitude",
                      "$where": where, "$order": "transit_timestamp,station_complex_id,payment_method,fare_class_category",
                      "$limit": 50000, "$offset": offset}
            old = next((p for p in manifest["mta"].get(f"{YEAR}-{month:02d}", {}).get("pages", []) if p["offset"] == offset), None)
            if old and not force_refresh and (ROOT / old["local_path"]).is_file() and sha(ROOT / old["local_path"]) == old["sha256"]:
                pages.append(old)
                continue
            url, body, rows = mta_request(params)
            if len(rows) != min(50000, expected - offset):
                raise ValueError(f"MTA page changed or truncated: {month} offset {offset}")
            digest = hashlib.sha256(body).hexdigest()
            path = RAW / "mta" / f"{YEAR}-{month:02d}" / digest / f"page_{offset:07d}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists() and sha(path) != digest:
                raise ValueError("immutable response checksum mismatch")
            if not path.exists():
                path.write_bytes(body)
            page = {"offset": offset, "limit": 50000, "rows": len(rows), "query_url": url,
                    "sha256": digest, "size_bytes": len(body), "retrieved_at_utc": utc(),
                    "schema_fingerprint": hashlib.sha256(json.dumps(sorted(rows[0]) if rows else []).encode()).hexdigest(),
                    "actual_observed_timestamp_range": [min(r["transit_timestamp"] for r in rows), max(r["transit_timestamp"] for r in rows)] if rows else None,
                    "local_path": str(path.relative_to(ROOT)).replace("\\", "/")}
            pages.append(page)
            manifest["mta"][f"{YEAR}-{month:02d}"] = {"pages": pages, "status": "partial"}
            save(manifest)
        if sum(p["rows"] for p in pages) != expected:
            raise ValueError("MTA page count mismatch")
        digest = hashlib.sha256("".join(p["sha256"] for p in pages).encode()).hexdigest()
        captured_at=utc()
        observed_ranges=[p.get("actual_observed_timestamp_range") for p in pages if p.get("actual_observed_timestamp_range")]
        manifest["mta"][f"{YEAR}-{month:02d}"] = {"source": "MTA Subway Hourly Ridership: Beginning 2025",
            "dataset_id": "5wq4-mkjj", "reporting_period": f"{YEAR}-{month:02d}", "where": where,
            "expected_rows": expected, "pages": pages, "count_response_sha256": hashlib.sha256(count_body).hexdigest(),
            "latest_observed_at_extraction": latest, "retrieved_at_utc": captured_at, "status": "verified",
            "actual_observed_timestamp_range": [min(x[0] for x in observed_ranges), max(x[1] for x in observed_ranges)] if observed_ranges else None,
            "source_snapshot_id": capture_id(f"mta-{YEAR}-{month:02d}",where,digest,captured_at)}
        save(manifest)
        print(f"MTA {month:02d}: {expected:,} rows {len(pages)} pages", flush=True)


def refresh_mta_metadata(manifest=None):
    manifest = existing() if manifest is None else manifest
    s=session()
    response=s.get("https://data.ny.gov/api/views/5wq4-mkjj.json",timeout=60)
    response.raise_for_status()
    body=response.content
    h=hashlib.sha256(body).hexdigest()
    path=RAW/"mta"/"metadata"/h/"dataset.json"
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists() and sha(path)!=h:
        raise ValueError("immutable metadata checksum mismatch")
    if not path.exists():path.write_bytes(body)
    data=response.json()
    ids="('225','607','610','611')"
    url,max_body,max_rows=mta_request({"$select":"max(transit_timestamp) as max_timestamp",
                                      "$where":f"transit_mode='subway' AND station_complex_id in {ids}"})
    max_h=hashlib.sha256(max_body).hexdigest()
    max_path=RAW/"mta"/"metadata"/max_h/"max_timestamp.json"
    max_path.parent.mkdir(parents=True,exist_ok=True)
    if max_path.exists() and sha(max_path)!=max_h:
        raise ValueError("immutable max timestamp checksum mismatch")
    if not max_path.exists():max_path.write_bytes(max_body)
    previous_metadata=manifest.get("mta_metadata",{})
    if (previous_metadata.get("dataset_metadata_sha256")==h and
        previous_metadata.get("max_response_sha256")==max_h and
        previous_metadata.get("latest_observed_timestamp")==max_rows[0]["max_timestamp"]):
        print(f"MTA metadata unchanged: latest observed {max_rows[0]['max_timestamp']}",flush=True)
        return
    manifest["mta_metadata"]={"dataset_metadata_url":response.url,"dataset_metadata_sha256":h,
        "dataset_metadata_local_path":str(path.relative_to(ROOT)).replace("\\","/"),
        "publisher_rows_updated_at":data.get("rowsUpdatedAt"),
        "publisher_view_last_modified":data.get("viewLastModified"),
        "max_query_url":url,"max_response_sha256":max_h,
        "max_response_local_path":str(max_path.relative_to(ROOT)).replace("\\","/"),
        "latest_observed_timestamp":max_rows[0]["max_timestamp"],"retrieved_at_utc":utc(),"status":"verified"}
    save(manifest)
    print(f"MTA metadata: latest observed {max_rows[0]['max_timestamp']}",flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", choices=("tlc", "mta", "mta-metadata"))
    p.add_argument("--months", nargs="*", type=int, default=list(range(1, 10)))
    p.add_argument("--force-refresh", action="store_true")
    a = p.parse_args()
    MANIFEST = RAW / ("tlc_manifest.json" if a.source=="tlc" else "mta_manifest.json")
    if a.source=="tlc":acquire_tlc(a.months)
    elif a.source=="mta":acquire_mta(a.force_refresh)
    else:refresh_mta_metadata()
