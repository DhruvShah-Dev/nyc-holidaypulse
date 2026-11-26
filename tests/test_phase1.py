import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_required_structure_and_docs():
    required = [
        "data/raw", "data/processed", "data/features", "data/forecasts", "data/validation",
        "docs", "src", "sql", "notebooks", "models", "reports", "dashboards", "tests",
        "PROJECT_PLAN.md", "docs/DATA_SOURCE_AUDIT.md", "docs/FORECASTING_PROBLEM.md",
        "docs/TARGET_DEFINITIONS.md", "docs/DATA_AVAILABILITY_MATRIX.md",
        "docs/LEAKAGE_RISK_REGISTER.md", "data/source_manifest.json", ".gitignore",
        "README.md", "requirements.txt", ".env.example",
    ]
    assert all((ROOT / item).exists() for item in required)


def test_manifest_provenance_and_no_fabricated_checksums():
    manifest = json.loads((ROOT / "data/source_manifest.json").read_text(encoding="utf-8"))
    assert manifest["schema_version"] == "1.0"
    assert len(manifest["sources"]) == 7
    for source in manifest["sources"]:
        assert source["landing_url"].startswith("https://")
        assert source["publisher"] and source["name"] and source["grain"]
        assert source["status"] and source["sample_check"]
        assert source["download_sha256"] is None


def test_probe_evidence_and_time_window_disclosures():
    probe = json.loads((ROOT / "data/validation/source_probe.json").read_text(encoding="utf-8"))["probes"]
    assert {r["LocationID"] for r in probe["taxi_zones"]["airport_rows"]} == {"132", "138"}
    assert probe["wujg-7c2s"]["columns"] == probe["5wq4-mkjj"]["columns"]
    assert probe["wujg-7c2s"]["latest"][0]["transit_timestamp"][:4] == "2024"
    assert probe["5wq4-mkjj"]["sample_2025"][0]["transit_timestamp"][:4] == "2025"
    old_ids = {row["station_complex_id"] for row in probe["wujg-7c2s"]["holiday_station_candidates"]}
    new_ids = {row["station_complex_id"] for row in probe["5wq4-mkjj"]["holiday_station_candidates"]}
    assert old_ids == new_ids == {"225", "607", "610", "611"}
    assert probe["mta_station_day_api"][0]["entries"] == "54507.0"
    for station in ("USW00094789", "USW00014732", "USW00094728"):
        assert len(probe[station]["sample"]) == 2
    audit = (ROOT / "docs/DATA_SOURCE_AUDIT.md").read_text(encoding="utf-8")
    assert "not verified" in audit.lower() or "unverified" in audit.lower()
    problem = (ROOT / "docs/FORECASTING_PROBLEM.md").read_text(encoding="utf-8")
    assert "2022–2023" in problem and "2024" in problem and "2025" in problem
