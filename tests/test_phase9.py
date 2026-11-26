"""Phase 9 static snapshot reconciliation checks."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "dashboards" / "app" / "public" / "data"


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def test_snapshot_counts_and_hashes():
    meta = load("metadata.json")
    assert meta["export_row_counts"] == {"forecasts": 50848, "test_forecasts": 40544, "issue_infeasible_test": 147, "missing_test_intervals": 336, "historical": 11688, "holidays": 19376, "baseline_comparison": 448}
    for name, details in meta["artifacts"].items():
        raw = (DATA / name).read_bytes()
        assert details["bytes"] == len(raw)
        assert details["sha256"] == hashlib.sha256(raw).hexdigest()
    assert len(load("holidays.json")["rows"]) == 19376
    assert len(load("baseline_comparison.json")) == 448


def test_forecast_keys_and_default_reconciliation():
    packed = load("forecasts.json")
    rows = [dict(zip(packed["columns"], values)) for values in packed["rows"]]
    key_cols = ["protocol", "series_id", "forecast_origin", "horizon", "target_date"]
    assert len({tuple(row[c] for c in key_cols) for row in rows}) == len(rows)
    test = [r for r in rows if r["target_split"] == "test"]
    assert sum(not r["point_issue_feasible"] for r in test) == 147
    assert sum(r["lower_90"] is None for r in test) == 336
    expected = {("recent_data", "airport_yellow_taxi"): (.10102025, .91364903), ("recent_data", "subway_station"): (.06646365, .91364903), ("publication_aware", "airport_yellow_taxi"): (.08669653, .88927577), ("publication_aware", "subway_station"): (.06360354, .88857939)}
    for (protocol, family), (wape, coverage) in expected.items():
        subset = [r for r in test if r["protocol"] == protocol and r["source_category"] == family and r["horizon"] == 7 and r["point_issue_feasible"]]
        actual_wape = sum(abs(r["actual"]-r["prediction"]) for r in subset)/sum(r["actual"] for r in subset)
        intervals = [r for r in subset if r["lower_90"] is not None and r["upper_90"] is not None]
        actual_coverage = sum(r["lower_90"] <= r["actual"] <= r["upper_90"] for r in intervals)/len(intervals)
        assert abs(actual_wape-wape) < 0.00001
        assert abs(actual_coverage-coverage) < 0.00001


def test_no_private_paths_or_credentials():
    for path in DATA.glob("*.json"):
        raw = path.read_text(encoding="utf-8").lower()
        assert "c:\\users\\" not in raw
        assert "d:\\data analyst" not in raw
        assert "password" not in raw
