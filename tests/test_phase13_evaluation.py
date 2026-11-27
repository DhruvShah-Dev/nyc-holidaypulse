import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from build_2026_forecast_features import OUT, targets
from evaluate_2026_frozen_policy import KEY, check_policy, metrics
from evaluate_training_weights import balanced_weights
from forecast_issue_preflight import sha256


@pytest.fixture(scope="module")
def rows():
    return pd.read_parquet(OUT / "historical_simulation_predictions.parquet")


def test_frozen_policy_and_hashes():
    p = check_policy()
    assert p["primary_horizon"] == 7
    assert p["frozen_inputs_sha256"]["champion_policy"] == sha256(ROOT / "data/forecasts/advanced/champion_model_policy.json")
    assert p["frozen_inputs_sha256"]["baseline_policy"] == sha256(ROOT / "data/forecasts/baselines/selected_benchmarks.json")
    hashes = json.loads((ROOT / "data/validation/phase12/frozen_hashes.json").read_text())
    assert all(sha256(ROOT / path) == digest for path, digest in hashes.items())


def test_2026_quality_and_feature_cutoffs():
    all_targets, new = targets()
    assert len(new) == 2388
    assert new.label_eligible.sum() == 2371
    assert not new.loc[~new.label_eligible, "target_value"].notna().any()
    grid = pd.read_parquet(OUT / "features_2026.parquet")
    assert not grid.duplicated(KEY).any()
    assert grid.available_predictor_cutoff.le(grid.forecast_origin).all()
    assert (grid.target_date - grid.forecast_origin).dt.days.eq(grid.horizon - 1).all()
    assert grid.loc[grid.target_date.eq("2026-10-01") & grid.source.eq("TLC"), "evaluation_eligible"].eq(False).all()


def test_predictions_preflight_and_alignment(rows):
    assert not rows.duplicated(KEY + ["model"]).any()
    assert (rows.target_date - rows.forecast_origin).dt.days.eq(rows.horizon - 1).all()
    scored = rows.loc[rows.eval_status.eq("scored")]
    assert scored.preflight_status.eq("issue_feasible").all()
    assert scored.actual.notna().all() and scored.prediction.notna().all()
    assert scored.loc[scored.reference_available_on.notna(), "reference_available_on"].le(scored.loc[scored.reference_available_on.notna(), "forecast_origin"]).all()
    selected = rows.loc[rows.is_selected & rows.horizon.eq(7)]
    assert not selected.duplicated(["protocol", "series_id", "target_date"]).any()


def test_metric_arithmetic():
    d = pd.DataFrame({"actual": [10., 20.], "prediction": [12., 16.], "eval_status": ["scored", "scored"], "label_eligible": [True, True]})
    m = metrics(d)
    assert m.wape_pct == pytest.approx(20)
    assert m.mae == pytest.approx(3)
    assert m.rmse == pytest.approx(np.sqrt(10))
    assert m.bias == pytest.approx(-1)


def test_matched_comparison_and_weights():
    pairs = pd.read_parquet(OUT / "matched_benchmark_rows.parquet")
    assert not pairs.duplicated(KEY).any()
    assert np.allclose(pairs.actual, pairs.benchmark_actual)
    sample = pd.DataFrame({"series_id": ["a", "a", "a", "b"], "target_date": pd.to_datetime(["2025-01-01", "2025-01-01", "2025-01-02", "2025-01-01"])})
    w = balanced_weights(sample)
    assert w[:2].sum() == pytest.approx(w[2])
    assert w.mean() == pytest.approx(1)


def test_refit_lineage_and_first_issue_rejection():
    d = pd.read_parquet(OUT / "refit_weight_predictions.parquet")
    assert d.loc[d.forecast_origin.eq("2026-01-01"), "preflight_status"].eq("issue_infeasible").all()
    assert d.loc[d.eval_status.eq("scored"), "preflight_status"].eq("issue_feasible").all()
    m = json.loads((OUT / "refit_model_metadata.json").read_text())
    assert all(x["fit_date"] == "2026-01-01 hypothetical" for x in m)
    assert all(x["training_max_assumed_availability"] <= "2026-01-01" for x in m)
    assert all(sha256(ROOT / x["artifact"]) == x["sha256"] for x in m)
