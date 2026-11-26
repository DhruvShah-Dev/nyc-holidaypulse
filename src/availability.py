"""Explicit historical TLC file availability assumption for backtest design."""
from __future__ import annotations

import calendar
from datetime import date, timedelta

ASSUMED_LAG_DAYS = 150


def assumed_available_on(source_month: str) -> date:
    year, month = map(int, source_month.split("-"))
    month_end = date(year, month, calendar.monthrange(year, month)[1])
    return month_end + timedelta(days=ASSUMED_LAG_DAYS)


def eligible_at_issue(source_month: str, issue_date: date) -> bool:
    return assumed_available_on(source_month) <= issue_date
