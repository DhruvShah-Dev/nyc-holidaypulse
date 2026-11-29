"""Rebuild current-vintage targets into a new version; leave frozen v2026 untouched."""
import json
import uuid

import build_2026_targets as builder
from prospective_pipeline import BASE, ROOT, iso, now, sha256, write_new


def main():
    run_id = now().strftime("%Y%m%dT%H%M%S%fZ") + "-" + uuid.uuid4().hex[:8]
    builder.OUT = BASE / "targets" / run_id
    builder.VAL = BASE / "target_validation" / run_id
    builder.VAL.mkdir(parents=True)
    tlc, sources, tlc_id, tlc_quality = builder.tlc(dynamic=True)
    mta, records, mta_id, mta_quality = builder.mta()
    canonical = builder.canonical(tlc, sources, mta, records)
    if any(r["label_eligible"] and (r["observed_demand"] is None or r["quality_status"] != "pass") for r in canonical):
        raise ValueError("incomplete target marked eligible")
    path = builder.OUT / "canonical_daily_targets.parquet"
    report = {"status": "validated_current_vintage", "created_at_utc": iso(now()),
        "canonical_path": str(path.relative_to(ROOT)).replace("\\", "/"), "canonical_sha256": sha256(path),
        "row_count": len(canonical), "eligible_count": sum(r["label_eligible"] for r in canonical),
        "tlc_snapshot_id": tlc_id, "mta_snapshot_id": mta_id,
        "latest_tlc_partition": max(k for k in sources if k.startswith("2026-")),
        "latest_mta_service_date": mta_quality["latest_observed_service_date"],
        "rule_version": "v2026.1_unchanged"}
    write_new(builder.OUT / "manifest.json", report)
    return report


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
