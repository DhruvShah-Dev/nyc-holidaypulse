"""Boundary and DST regressions for the versioned 2026 target rules."""
from datetime import date

from src.build_airport_targets import coverage_and_count
from src.build_2026_targets import expected_hours


def test_january_dropoff_needs_december_partition():
    required, status, count = coverage_and_count(date(2026, 1, 1), "dropoff", {"2026-01"}, 3)
    assert required == {"2025-12", "2026-01"}
    assert status == "partial" and count == 3  # Legacy helper exposes partial count; v2026 suppresses it.


def test_october_observation_cannot_complete_october():
    required, status, count = coverage_and_count(date(2026, 10, 1), "dropoff", {"2026-09"}, 7)
    assert required == {"2026-09", "2026-10"}
    assert status == "partial" and count == 7


def test_new_york_dst_day_lengths():
    assert expected_hours(date(2026, 3, 7)) == 24
    assert expected_hours(date(2026, 3, 8)) == 23
    assert expected_hours(date(2026, 11, 1)) == 25
    assert expected_hours(date(2026, 11, 2)) == 24
