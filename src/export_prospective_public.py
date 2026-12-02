"""Export only ledger-committed, verified prospective points for the static site."""
from __future__ import annotations

import argparse
import json
import math
import sqlite3
from datetime import timedelta
from pathlib import Path

import prospective_issuance as tx
import prospective_pipeline as pp
from forecast_issue_preflight import instant, sha256


def latest_issued(base: Path):
    ledger = base / "issuance_ledger.sqlite3"
    if not ledger.is_file():
        return None
    db = sqlite3.connect(f"file:{ledger.as_posix()}?mode=ro", uri=True)
    try:
        return db.execute("SELECT request_id,issuance_id,issued_at_utc,package_path,manifest_sha256,records_sha256 "
                          "FROM issuance WHERE lifecycle_status='ISSUED' ORDER BY issued_at_utc DESC LIMIT 1").fetchone()
    finally:
        db.close()


def build_snapshot(base: Path = pp.BASE):
    entry = latest_issued(base)
    if entry is None:
        raise ValueError("no committed issuance exists")
    request_id, issuance_id, issued_at, package_path, manifest_sha, records_sha = entry
    path = Path(package_path)
    manifest = tx.verify_package(path, (request_id, issued_at, manifest_sha))
    if sha256(path / "records.json") != records_sha or manifest["issuance_id"] != issuance_id:
        raise ValueError("ledger-records identity mismatch")
    if manifest["convention"] != tx.CONVENTION or manifest["interval_status"] != "unavailable":
        raise ValueError("unsupported prospective forecast contract")
    rows = tx.read(path / "records.json")
    policy = tx.read(pp.ROOT / "config/prospective_issuance_policy_v1.json")
    if len(rows) != 56 or manifest["series"] != policy["series"] or manifest["horizons"] != policy["horizons"]:
        raise ValueError("incomplete public forecast grid")
    local_day = instant(issued_at).astimezone(pp.NY).date()
    seen = set()
    public = []
    for row in rows:
        series, horizon = row["series_id"], row["horizon"]
        key = (series, horizon)
        expected_unit = "estimated_subway_entries" if series.startswith("mta_") else "recorded_yellow_taxi_trips"
        if (key in seen or series not in policy["series"] or type(horizon) is not int or
                horizon not in policy["horizons"] or row["target_date"] != (local_day + timedelta(days=horizon)).isoformat() or
                row["target_date"] <= local_day.isoformat() or row["target_unit"] != expected_unit or
                row["status"] != "ISSUED" or row["preflight"]["status"] != "issue_feasible" or
                row["interval_status"] != "unavailable" or row["actual_issuance_at_utc"] != issued_at or
                row["issuance_id"] != issuance_id or not math.isfinite(row["point_forecast"]) or
                row["point_forecast"] < 0 or any(row.get(field) is not None for field in
                ("lower_80", "upper_80", "lower_90", "upper_90"))):
            raise ValueError("invalid issued public row")
        seen.add(key)
        public.append({"series_id": series, "horizon": horizon, "target_date": row["target_date"],
                       "point_forecast": row["point_forecast"], "target_unit": expected_unit,
                       "method": row["method"], "reference_service_date": row.get("reference_service_date")})
    if seen != {(s, h) for s in policy["series"] for h in policy["horizons"]}:
        raise ValueError("public grid has missing or duplicate rows")
    public.sort(key=lambda r: (policy["series"].index(r["series_id"]), r["horizon"]))
    return {"schema_version": 1, "status": "ISSUED", "issuance_id": issuance_id,
            "issued_at_utc": issued_at, "issued_at_ny": manifest["issued_at_ny"],
            "convention": manifest["convention"], "model_id": manifest["model_id"],
            "model_sha256": manifest["model_sha256"], "package_manifest_sha256": manifest_sha,
            "records_sha256": records_sha, "interval_status": "unavailable",
            "freshness": {s: {"latest_complete_observation_date": v["latest_complete_observation_date"],
                              "history_age_days": v["history_age_days"]} for s, v in manifest["freshness"].items()},
            "rows": public}


def export(output: Path, base: Path = pp.BASE):
    snapshot = build_snapshot(base)
    output.mkdir(parents=True, exist_ok=True)
    version = output / "issues" / (snapshot["issuance_id"] + ".json")
    version.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(snapshot, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    if version.exists() and version.read_text(encoding="utf-8") != raw:
        raise ValueError("versioned public snapshot changed")
    if not version.exists():
        version.write_text(raw, encoding="utf-8")
    latest = output / "prospective_latest.json"
    temp = output / ".prospective_latest.tmp"
    temp.write_text(raw, encoding="utf-8")
    temp.replace(latest)
    return {"issuance_id": snapshot["issuance_id"], "rows": len(snapshot["rows"]),
            "public_sha256": sha256(latest), "path": str(latest)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(export(args.output), indent=2))
