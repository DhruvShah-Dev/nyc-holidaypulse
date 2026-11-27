"""Historical holiday calendar for descriptive analysis (never a forecast feature table)."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "analysis"


def thanksgiving(year):
    november = pd.Timestamp(year, 11, 1)
    first_thursday = november + pd.Timedelta(days=(3 - november.weekday()) % 7)
    return first_thursday + pd.Timedelta(days=21)


def build_calendar(start="2022-01-01", end="2025-12-31"):
    dates = pd.date_range(start, end, freq="D")
    c = pd.DataFrame({"service_date": dates})
    c["year"] = c.service_date.dt.year
    c["month"] = c.service_date.dt.month
    c["weekday"] = c.service_date.dt.dayofweek
    c["weekday_name"] = c.service_date.dt.day_name()
    c["weekend"] = c.weekday.ge(5)
    c["season_start_year"] = c.year.where(c.month.ge(11), c.year - 1)
    c["holiday_season"] = (c.service_date.ge(pd.to_datetime(c.season_start_year.astype(str) + "-11-15")) & c.service_date.le(pd.to_datetime((c.season_start_year + 1).astype(str) + "-01-07")))
    c["complete_season"] = c.holiday_season & c.season_start_year.isin([2022, 2023, 2024])
    events = []
    for year in range(dates.min().year - 1, dates.max().year + 2):
        events.extend([("thanksgiving", thanksgiving(year)), ("christmas_eve", pd.Timestamp(year, 12, 24)), ("christmas", pd.Timestamp(year, 12, 25)), ("new_year_eve", pd.Timestamp(year, 12, 31)), ("new_year", pd.Timestamp(year, 1, 1))])
    for name in ["thanksgiving", "christmas_eve", "christmas", "new_year_eve", "new_year"]:
        anchors = [d for n, d in events if n == name]
        c[f"days_from_{name}"] = c.service_date.map(lambda d: min(((d-a).days for a in anchors), key=abs))
    c["major_event_exclusion"] = False
    for name in ["thanksgiving", "christmas", "new_year"]:
        c["major_event_exclusion"] |= c[f"days_from_{name}"].abs().le(7)
    return c


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    build_calendar().to_csv(OUT / "holiday_calendar.csv", index=False)
