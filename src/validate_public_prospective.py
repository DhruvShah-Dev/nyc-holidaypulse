"""Dependency-free validation of a public prospective snapshot."""
from __future__ import annotations

import argparse
import json
import math
from datetime import date, timedelta
from pathlib import Path

SERIES = ("jfk_pickup", "jfk_dropoff", "lga_pickup", "lga_dropoff",
          "mta_225", "mta_607", "mta_610", "mta_611")


def validate(path: Path, *, require_issue=True):
    value = json.loads(path.read_text(encoding="utf-8"))
    if value.get("status") == "NO_ISSUE" and not require_issue and value.get("rows") == []:
        return value
    if (value.get("schema_version") != 1 or value.get("status") != "ISSUED" or
            value.get("convention") != "prospective_next_full_day_v1" or
            value.get("interval_status") != "unavailable" or not value.get("issuance_id") or
            not value.get("package_manifest_sha256") or not value.get("records_sha256")):
        raise ValueError("invalid public issuance metadata")
    allowed_top = {"schema_version", "status", "issuance_id", "issued_at_utc", "issued_at_ny",
                   "convention", "model_id", "model_sha256", "package_manifest_sha256",
                   "records_sha256", "interval_status", "freshness", "rows"}
    if set(value) != allowed_top:
        raise ValueError("unexpected public field")
    freshness = value["freshness"]
    if (set(freshness) != set(SERIES) or any(set(item) != {"latest_complete_observation_date", "history_age_days"}
                                             for item in freshness.values())):
        raise ValueError("invalid public freshness fields")
    issued = date.fromisoformat(value["issued_at_ny"][:10])
    rows = value.get("rows")
    if not isinstance(rows, list) or len(rows) != 56:
        raise ValueError("public grid must contain 56 rows")
    seen = set()
    for row in rows:
        if set(row) != {"series_id", "horizon", "target_date", "point_forecast", "target_unit",
                        "method", "reference_service_date"}:
            raise ValueError("unexpected public row field")
        key = (row["series_id"], row["horizon"])
        expected_unit = "estimated_subway_entries" if key[0].startswith("mta_") else "recorded_yellow_taxi_trips"
        if (key in seen or key[0] not in SERIES or type(key[1]) is not int or key[1] not in range(1, 8) or
                row["target_date"] != (issued + timedelta(days=key[1])).isoformat() or
                row["target_unit"] != expected_unit or not math.isfinite(row["point_forecast"]) or
                row["point_forecast"] < 0 or "actual" in row):
            raise ValueError("invalid public forecast row")
        seen.add(key)
    if seen != {(s, h) for s in SERIES for h in range(1, 8)}:
        raise ValueError("missing public forecast key")
    return value


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--allow-empty", action="store_true")
    parser.add_argument("--verify-version", action="store_true")
    args = parser.parse_args()
    value = validate(args.path, require_issue=not args.allow_empty)
    if args.verify_version and value["status"] == "ISSUED":
        version = args.path.parent / "issues" / (value["issuance_id"] + ".json")
        if version.read_bytes() != args.path.read_bytes():
            raise ValueError("versioned issue differs from latest pointer")
    print(f"Public prospective contract passed: {value['status']}")
