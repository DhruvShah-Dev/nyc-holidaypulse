"""Focused regressions for corrected historical calibration and exports."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from build_forecast_reporting import AUDIT, KEY, OUT, V2
from validate_forecast_reporting import run


def test_phase8_reporting_reconciliation():
    assert run()["failed"] == 0


def test_late_2024_tlc_labels_cannot_calibrate_protocol_b_at_january_freeze():
    d = pd.read_parquet(AUDIT / "phase8_calibration_observation_audit.parquet")
    late = d.loc[d.phase.eq("locked_2025") & d.protocol.eq("publication_aware") & d.source.eq("TLC") & d.target_date.ge("2024-08-01")]
    assert len(late) > 0
    assert not late.residual_eligible.any()
    assert late.label_available_on.gt("2025-01-01").all()


def test_future_fit_residuals_excluded_and_early_test_points_disclosed():
    d = pd.read_parquet(AUDIT / "phase8_calibration_observation_audit.parquet")
    bad = d.loc[d.phase.eq("locked_2025") & ~d.model_fit_by_issue]
    assert len(bad) == 147
    assert not bad.residual_eligible.any()
    f = pd.read_parquet(OUT / "fact_historical_forecasts.parquet")
    u = pd.read_parquet(OUT / "fact_forecast_uncertainty.parquet")
    early = f.loc[~f.point_issue_feasible, KEY].merge(u, on=KEY, validate="one_to_one")
    assert len(early) == 147
    assert early[["lower_80", "upper_80", "lower_90", "upper_90"]].isna().all().all()


def test_versioned_bounds_preserve_original_phase7_and_frozen_points():
    old = pd.read_parquet(ROOT / "data/forecasts/reliability/forecast_intervals.parquet")
    new = pd.read_parquet(V2 / "forecast_intervals_v2.parquet")
    d = old[KEY + ["prediction", "actual"]].merge(new[KEY + ["prediction", "actual"]], on=KEY, validate="one_to_one", suffixes=("_old", "_new"))
    assert len(d) == len(old) == len(new)
    assert np.allclose(d.prediction_old, d.prediction_new)
    assert np.allclose(d.actual_old, d.actual_new)


def test_holiday_examples_include_each_2025_anchor_and_a_miss():
    examples = pd.read_csv(OUT / "historical_forecast_examples.csv", parse_dates=["target_date"])
    assert set(examples.holiday) == {"thanksgiving", "christmas", "new_year"}
    assert set(examples.source_category) == {"airport_yellow_taxi", "subway_station"}
    assert set(examples.example_selection) == {"largest_absolute_error", "median_rank_absolute_error"}
    assert examples.target_date.dt.year.eq(2025).all()
    assert examples.absolute_error.max() > 10000
