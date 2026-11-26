"""Focused Phase 7 regression checks."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from calibrate_intervals import OUT, POLICY, apply_policy, build_policy, champion_rows, quantile
from evaluate_intervals import interval_metric


def test_residual_quantile_order_and_formula():
    values = np.arange(1, 101, dtype=float)
    assert quantile(values, .8) == 81.0
    assert quantile(values, .9) == 91.0


def test_future_validation_outcomes_do_not_change_prior_calibration():
    original = champion_rows("validation")
    changed = original.copy()
    changed.loc[changed.target_date.gt("2024-04-30"), "actual"] = 1e9
    prior = build_policy(original)["phases"]["diagnostic_2024"]
    after = build_policy(changed)["phases"]["diagnostic_2024"]
    assert prior == after


def test_issue_before_calibration_cutoff_has_missing_bounds():
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    test = champion_rows("test")
    early = test.loc[test.forecast_origin.lt("2025-01-01")].head(25)
    result = apply_policy(early, policy, "locked_2025")
    assert result.interval_availability_status.eq("calibration_not_yet_available_at_issue").all()
    assert result[["lower_80", "upper_80", "lower_90", "upper_90"]].isna().all().all()
    np.testing.assert_array_equal(result.prediction.to_numpy(), early.prediction.to_numpy())


def test_saved_90_interval_contains_80_interval():
    d = pd.read_parquet(OUT / "forecast_intervals.parquet")
    good = d.loc[d.interval_availability_status.eq("available")]
    assert good.lower_90.le(good.lower_80).all()
    assert good.upper_90.ge(good.upper_80).all()
    assert good.lower_80.ge(0).all()


def test_interval_metric_counts_missing_separately():
    d = pd.read_parquet(OUT / "forecast_intervals.parquet")
    test = d.loc[d.interval_phase.eq("locked_2025")]
    metric = interval_metric(test, .9)
    assert metric["interval_forecasts"] == 40208
    assert metric["missing_intervals"] == 336
    assert metric["eligible_forecasts"] == 40544
