"""Rebuild current-vintage targets into a new version; leave frozen v2026 untouched."""
import contextlib
import json
import sys
import uuid
from datetime import date

import build_2026_targets as builder
from prospective_pipeline import BASE, ROOT, NY, iso, now, sha256, write_new


def main():
    run_id = now().strftime("%Y%m%dT%H%M%S%fZ") + "-" + uuid.uuid4().hex[:8]
    builder.OUT = BASE / "targets" / run_id
    builder.VAL = BASE / "target_validation" / run_id
    builder.VAL.mkdir(parents=True)
    builder.configure_year(2026)
    tlc, sources, tlc_id, tlc_quality = builder.tlc(dynamic=True)
    mta, records, mta_id, mta_quality = builder.mta()
    canonical = builder.canonical(tlc, sources, mta, records)
    years = [2026]
    latest_tlc = max(k for k in sources if k.startswith("2026-"))
    latest_mta = mta_quality["latest_observed_service_date"]
    # Append each later verified year; keep its raw lineage and quality rules separate.
    for year in range(2027, now().astimezone(NY).year + 1):
        raw = ROOT / f"data/raw/{year}"
        if not (raw / "mta_manifest.json").is_file():
            continue
        mta_source = json.loads((raw / "mta_manifest.json").read_text()).get("mta", {})
        if not any(v.get("status") == "verified" for v in mta_source.values()):
            continue
        builder.configure_year(year)
        builder.OUT = BASE / "targets" / run_id / str(year)
        builder.VAL = BASE / "target_validation" / run_id / str(year)
        builder.VAL.mkdir(parents=True, exist_ok=True)
        tlc_source = json.loads((raw / "tlc_manifest.json").read_text()).get("tlc", {}) if (raw / "tlc_manifest.json").is_file() else {}
        if any(v.get("status") == "verified" for v in tlc_source.values()):
            year_tlc, year_sources, _, _ = builder.tlc(dynamic=True)
            latest_tlc = max(latest_tlc, *(k for k in year_sources if k.startswith(f"{year}-")))
        else:
            year_tlc, year_sources = [], {}
        year_mta, year_records, _, quality = builder.mta()
        year_rows = builder.canonical(year_tlc, year_sources, year_mta, year_records)
        canonical = [r for r in canonical if r["service_date"].year < year] + year_rows
        latest_mta = quality["latest_observed_service_date"]
        years.append(year)
    builder.OUT = BASE / "targets" / run_id
    builder.configure_year(2026)
    builder.write(builder.OUT / "canonical_daily_targets.parquet", canonical)
    if any(r["label_eligible"] and (r["observed_demand"] is None or r["quality_status"] != "pass") for r in canonical):
        raise ValueError("incomplete target marked eligible")
    path = builder.OUT / "canonical_daily_targets.parquet"
    report = {"status": "validated_current_vintage", "created_at_utc": iso(now()),
        "canonical_path": str(path.relative_to(ROOT)).replace("\\", "/"), "canonical_sha256": sha256(path),
        "row_count": len(canonical), "eligible_count": sum(r["label_eligible"] for r in canonical),
        "tlc_snapshot_id": tlc_id, "mta_snapshot_id": mta_id,
        "latest_tlc_partition": latest_tlc,
        "latest_mta_service_date": latest_mta,
        "source_years": years,
        "rule_version": "annual_quality_v1" if len(years) > 1 else "v2026.1_unchanged"}
    write_new(builder.OUT / "manifest.json", report)
    return report


if __name__ == "__main__":
    with contextlib.redirect_stdout(sys.stderr):
        result = main()
    print(json.dumps(result, indent=2))
