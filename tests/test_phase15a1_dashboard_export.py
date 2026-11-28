import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/forecasts/evaluation_2026/v1"
EXPORT = ROOT / "dashboards/app/public/data/simulation_2026.json"
if not (SOURCE / "historical_simulation_predictions.parquet").exists() or not (SOURCE / "matched_benchmark_rows.parquet").exists():
    pytest.skip("Frozen Phase 13 Parquet artifacts are required for local reconciliation", allow_module_level=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_frozen_lineage_and_reconciliation():
    export = json.loads(EXPORT.read_text())
    checks = json.loads((SOURCE / "validation_checks.json").read_text())
    assert export["lineage"]["policy_sha256"] == digest(SOURCE / "evaluation_policy.json") == checks["policy_sha256"]
    assert export["lineage"]["predictions_sha256"] == digest(SOURCE / "historical_simulation_predictions.parquet") == checks["prediction_rows_sha256"]
    assert export["lineage"]["matched_rows_sha256"] == digest(SOURCE / "matched_benchmark_rows.parquet")
    observed = {(r["protocol"], r["family"]): round(100 * r["absolute_error_sum"] / r["actual_sum"], 2) for r in export["primary"]}
    assert observed == {("recent_data", "airport"): 15.25, ("recent_data", "subway"): 8.68,
                        ("publication_aware", "airport"): 18.82, ("publication_aware", "subway"): 9.07}
    assert sum(r["n"] for r in export["primary"]) == checks["selected_h7_scored"]


def test_matched_benchmark_keys_and_no_intervals():
    export = json.loads(EXPORT.read_text())
    rows = pd.read_parquet(SOURCE / "matched_benchmark_rows.parquet")
    keys = ["protocol", "series_id", "forecast_origin", "horizon", "target_date"]
    assert not rows.duplicated(keys).any()
    assert (rows.actual == rows.benchmark_actual).all()
    for record in export["benchmarks"]:
        subset = rows.loc[rows.protocol.eq(record["protocol"]) & rows.series_id.eq(record["series_id"])]
        assert len(subset) == record["matched_n"]
        assert round(100 * subset.selected_abs_error.sum() / subset.actual.sum(), 8) == round(record["selected_wape_pct"], 8)
        assert round(100 * subset.benchmark_abs_error.sum() / subset.actual.sum(), 8) == round(record["benchmark_wape_pct"], 8)
    assert "intervals" not in export
    assert export["periods"] == {"airport": ["2026-01-01", "2026-09-30"], "station": ["2026-01-01", "2026-11-19"]}
