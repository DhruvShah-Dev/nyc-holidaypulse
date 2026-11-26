"""Focused regression checks for historical calendar and Phase 3 outputs."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from build_holiday_calendar import build_calendar, thanksgiving
from validate_eda import validate


def test_calendar():
    c=build_calendar()
    assert thanksgiving(2024).strftime("%Y-%m-%d")=="2024-11-28"
    assert c.loc[c.service_date.eq("2025-12-31"),"complete_season"].iloc[0]==False


def test_analytical_reconciliation():
    assert validate()["common_days"]==1460
