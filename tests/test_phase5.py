"""Phase 5 baseline and leakage regression tests."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))

import pandas as pd
from backtest_baselines import prior_year_reference
from evaluate_baselines import select_benchmarks
from validate_baselines import perturbation_check, validate
import pytest


def test_prior_year_holiday_matching():
    assert prior_year_reference(pd.Timestamp("2025-11-27"))==pd.Timestamp("2024-11-28")
    assert prior_year_reference(pd.Timestamp("2024-12-31"))==pd.Timestamp("2023-12-31")
    assert prior_year_reference(pd.Timestamp("2025-06-03"))==pd.Timestamp("2024-06-04")


def test_baseline_contract_and_metrics():
    assert validate()["selected_policies"]==16


def test_future_observations_do_not_change_forecasts():
    assert perturbation_check()["future_observation_perturbation"]=="passed"


def test_benchmark_selection_rejects_test_rows():
    forecasts=pd.read_parquet(Path(__file__).resolve().parents[1]/"data"/"forecasts"/"baselines"/"baseline_predictions.parquet")
    with pytest.raises(AssertionError):
        select_benchmarks(forecasts.loc[forecasts.target_split.eq("test")])
