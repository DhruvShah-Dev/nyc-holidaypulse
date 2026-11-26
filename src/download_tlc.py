"""Retry-safe, resumable download of official TLC yellow-taxi monthly Parquet files."""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import pyarrow.parquet as pq
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "tlc" / "yellow"
REGISTRY = ROOT / "data" / "validation" / "tlc_files.json"
BASE = "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_{}.parquet"
PILOT = ("2022-02", "2023-12", "2024-11", "2025-12")
LOG = logging.getLogger("download_tlc")


def months():
    return [f"{year}-{month:02d}" for year in range(2022, 2026) for month in range(1, 13)]


def sha256(path: Path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def head(month: str):
    url = BASE.format(month)
    for attempt in range(4):
        try:
            response = requests.head(url, timeout=30, allow_redirects=True)
            if response.status_code == 404:
                return {"month": month, "url": url, "status": "unavailable", "http_status": 404}
            response.raise_for_status()
            return {"month": month, "url": url, "status": "available", "http_status": response.status_code,
                    "remote_bytes": int(response.headers["Content-Length"]),
                    "last_modified_http": response.headers.get("Last-Modified"),
                    "etag": response.headers.get("ETag"),
                    "accept_ranges": response.headers.get("Accept-Ranges")}
        except Exception as exc:
            if attempt == 3:
                return {"month": month, "url": url, "status": "head_error", "error": str(exc)}
            time.sleep(2 ** attempt)


def download(info: dict):
    if info["status"] != "available":
        return info
    month, url, size = info["month"], info["url"], info["remote_bytes"]
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / f"yellow_tripdata_{month}.parquet"
    part = path.with_suffix(".parquet.part")
    if path.exists() and path.stat().st_size == size:
        try:
            meta = pq.read_metadata(path)
            return {**info, "status": "verified", "local_path": str(path.relative_to(ROOT)),
                    "downloaded_at_utc": datetime.now(timezone.utc).isoformat(), "bytes": size,
                    "sha256": sha256(path), "row_count": meta.num_rows, "row_groups": meta.num_row_groups,
                    "schema": str(meta.schema)}
        except Exception:
            path.rename(part)
    for attempt in range(5):
        try:
            offset = part.stat().st_size if part.exists() else 0
            headers = {"Range": f"bytes={offset}-"} if offset else {}
            with requests.get(url, headers=headers, stream=True, timeout=(20, 120)) as response:
                response.raise_for_status()
                if offset and response.status_code != 206:
                    offset = 0  # Server ignored Range; replace partial content.
                if response.status_code == 206 and not offset:
                    raise ValueError("unexpected partial response")
                mode = "ab" if offset else "wb"
                with part.open(mode) as handle:
                    for chunk in response.iter_content(chunk_size=4 * 1024 * 1024):
                        if chunk:
                            handle.write(chunk)
            if part.stat().st_size != size:
                raise IOError(f"size mismatch: {part.stat().st_size} vs {size}")
            meta = pq.read_metadata(part)
            if meta.num_rows <= 0:
                raise ValueError("empty Parquet metadata")
            part.replace(path)
            result = {**info, "status": "verified", "local_path": str(path.relative_to(ROOT)),
                      "downloaded_at_utc": datetime.now(timezone.utc).isoformat(), "bytes": size,
                      "sha256": sha256(path), "row_count": meta.num_rows,
                      "row_groups": meta.num_row_groups, "schema": str(meta.schema)}
            LOG.info("verified %s: %s rows, %s bytes", month, meta.num_rows, size)
            return result
        except Exception as exc:
            LOG.warning("%s attempt %s failed: %s", month, attempt + 1, exc)
            if attempt == 4:
                return {**info, "status": "download_error", "error": str(exc),
                        "partial_bytes": part.stat().st_size if part.exists() else 0}
            time.sleep(2 ** attempt)


def save_registry(records):
    REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    payload = {"schema_version": "1.0", "updated_at_utc": datetime.now(timezone.utc).isoformat(),
               "records": {item["month"]: item for item in sorted(records, key=lambda x: x["month"])}}
    temporary = REGISTRY.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    temporary.replace(REGISTRY)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot", action="store_true", help="Only four representative files")
    parser.add_argument("--inventory-only", action="store_true", help="Check HEAD metadata without downloading")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    selected = PILOT if args.pilot else months()
    existing = json.loads(REGISTRY.read_text(encoding="utf-8"))["records"] if REGISTRY.exists() else {}
    with ThreadPoolExecutor(max_workers=max(1, min(args.workers, 8))) as pool:
        future_map = {pool.submit(head, month): month for month in selected}
        inventory = [future.result() for future in as_completed(future_map)]
    for item in inventory:
        old = existing.get(item["month"], {})
        if old.get("status") == "verified" and old.get("remote_bytes") == item.get("remote_bytes") \
                and old.get("etag") == item.get("etag"):
            path = ROOT / old["local_path"]
            if path.exists() and path.stat().st_size == old["bytes"] and sha256(path) == old["sha256"]:
                item = old
        existing[item["month"]] = item
    save_registry(existing.values())
    if args.inventory_only:
        print(json.dumps({"available": sum(x["status"] == "available" for x in inventory),
                          "bytes": sum(x.get("remote_bytes", 0) for x in inventory)}, indent=2))
        return
    pending = [existing[m] for m in selected if existing[m]["status"] == "available"]
    with ThreadPoolExecutor(max_workers=max(1, min(args.workers, 8))) as pool:
        futures = {pool.submit(download, item): item["month"] for item in pending}
        for future in as_completed(futures):
            item = future.result()
            existing[item["month"]] = item
            save_registry(existing.values())
    print(json.dumps({"verified": sum(existing[m]["status"] == "verified" for m in selected),
                      "selected": len(selected),
                      "errors": [m for m in selected if existing[m]["status"] not in ("verified", "unavailable")]}, indent=2))


if __name__ == "__main__":
    main()
