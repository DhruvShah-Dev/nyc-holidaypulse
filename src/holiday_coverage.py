"""Calendar-defined 2022–2026 holiday windows and observed target coverage."""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "validation" / "holiday_coverage.json"


def thanksgiving(year):
    first = date(year, 11, 1)
    first_thursday = first + timedelta(days=(3 - first.weekday()) % 7)
    return first_thursday + timedelta(weeks=3)


def days(start, end):
    cursor = start
    while cursor <= end:
        yield cursor
        cursor += timedelta(days=1)


def classify(window_days, observed):
    n = sum(day in observed for day in window_days)
    return {"status": "complete" if n == len(window_days) else "partial" if n else "unavailable",
            "observed_days": n, "expected_days": len(window_days)}


def main():
    con = duckdb.connect()
    tlc = {r[0] for r in con.execute("SELECT DISTINCT service_date FROM 'data/processed/tlc_airport_daily.parquet' WHERE coverage_status='complete'").fetchall()}
    mta = {r[0] for r in con.execute("SELECT DISTINCT service_date FROM 'data/processed/mta_station_daily.parquet'").fetchall()}
    windows = []
    for year in range(2022, 2026):
        th = thanksgiving(year)
        definitions = {
            "thanksgiving": (th - timedelta(days=1), th + timedelta(days=1)),
            "christmas": (date(year, 12, 23), date(year, 12, 26)),
            "new_year_transition": (date(year, 12, 30), date(year + 1, 1, 2)),
            "seasonal_study": (date(year, 11, 15), date(year + 1, 1, 7)),
        }
        for kind, (start, end) in definitions.items():
            span = list(days(start, end))
            windows.append({"season": f"{year}-{year+1}", "window": kind,
                            "anchor_date": (th if kind == "thanksgiving" else date(year, 12, 25)
                                            if kind == "christmas" else date(year + 1, 1, 1)
                                            if kind == "new_year_transition" else None).isoformat() if kind != "seasonal_study" else None,
                            "start": start.isoformat(), "end": end.isoformat(),
                            "tlc_yellow_daily": classify(span, tlc), "mta_station_daily": classify(span, mta),
                            "noaa_daily": {"status": "unverified", "reason": "only representative samples fetched"},
                            "bts_ontime": {"status": "unverified", "reason": "only November 2024 sample fetched"},
                            "panynj_atd": {"status": "unverified", "reason": "monthly source CSV not retrieved"},
                            "event_calendar": {"status": "rules_only", "reason": "event dates not comprehensively sourced"}})
    OUT.write_text(json.dumps({"definitions": "Thanksgiving Wed-Fri; Christmas Dec 23-26; New Year Dec 30-Jan 2; season Nov 15-Jan 7",
                               "windows": windows}, indent=2), encoding="utf-8")
    print(json.dumps({"windows": len(windows), "tlc_complete": sum(w["tlc_yellow_daily"]["status"] == "complete" for w in windows),
                      "mta_complete": sum(w["mta_station_daily"]["status"] == "complete" for w in windows)}, indent=2))


if __name__ == "__main__":
    main()
