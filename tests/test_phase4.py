"""Leakage-focused Phase 4 regression checks."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))

import pandas as pd
from build_forecast_features import calendar_features, load_targets, origin_history, policy_config
from validate_forecast_features import perturbation_checks, validate


def test_contract_and_splits():
    assert validate()["feature_rows_per_protocol"]==81480


def test_holiday_calendar():
    c=calendar_features()
    assert c.loc[c.target_date.eq("2023-11-23"),"is_thanksgiving"].iloc[0]
    assert c.loc[c.target_date.eq("2024-12-24"),"is_christmas_eve"].iloc[0]
    assert c.loc[c.target_date.eq("2025-01-01"),"is_new_year"].iloc[0]


def test_future_and_unpublished_perturbations():
    assert perturbation_checks()["tlc_release_boundary"]=="passed"


def test_mta_policy_is_independent():
    p=policy_config()
    s=load_targets().loc[lambda x:x.series_id.eq("mta_611")]
    issue=pd.DatetimeIndex([pd.Timestamp("2024-12-25")])
    original=origin_history(s,issue,"publication_aware",p)
    other={**p,"publication_aware":{**p["publication_aware"],"mta_daily_lag_days":35}}
    changed=origin_history(s,issue,"publication_aware",other)
    assert original.last_observation_available_date.iloc[0]!=changed.last_observation_available_date.iloc[0]
    assert p["publication_aware"]["tlc_month_end_lag_days"]==other["publication_aware"]["tlc_month_end_lag_days"]
