"""Release claims are independently checked against frozen reporting facts."""
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
KEY = ["protocol", "series_id", "forecast_origin", "horizon", "target_date"]


def test_portfolio_manifest_against_reporting_facts():
    manifest = json.loads((ROOT / "reports/PORTFOLIO_METRICS.json").read_text())
    metrics = {x["name"]: x for x in manifest["metrics"]}
    f = pd.read_parquet(ROOT / "data/reporting/fact_historical_forecasts.parquet")
    u = pd.read_parquet(ROOT / "data/reporting/fact_forecast_uncertainty.parquet")
    test = f[f.target_split.eq("test") & f.horizon.eq(7)]
    for cat in ("airport_yellow_taxi", "subway_station"):
        rows = test[test.protocol.eq("publication_aware") & test.source_category.eq(cat)]
        for eligible in (False, True):
            sample = rows[rows.point_issue_feasible] if eligible else rows
            name = f"wape_publication_aware_{cat}_{'eligible' if eligible else 'all_rows'}_h7_2025"
            expected = 100 * (sample.actual - sample.prediction).abs().sum() / sample.actual.sum()
            assert abs(expected - metrics[name]["value"]) < 1e-7
            assert metrics[name]["denominator"] == sample.actual.sum()
        available = rows[rows.point_issue_feasible].merge(u[KEY + ["lower_90", "upper_90"]], on=KEY, validate="one_to_one")
        available = available[available.lower_90.notna() & available.upper_90.notna()]
        hits = ((available.actual >= available.lower_90) & (available.actual <= available.upper_90)).sum()
        coverage = metrics[f"coverage90_publication_aware_{cat}_eligible_h7_2025"]
        assert coverage["numerator"] == hits and coverage["denominator"] == len(available)
    assert metrics["target_series"]["value"] == 8


def test_browser_extract_preserves_keys_bounds_and_source_hashes():
    data = ROOT / "dashboards/app/public/data"
    meta = json.loads((data / "metadata.json").read_text())
    p = json.loads((data / "forecasts.json").read_text())
    assert len(p["rows"]) == 50848
    cols = p["columns"]
    assert {"interval_availability_status", "lower_80", "upper_80", "lower_90", "upper_90", "point_issue_feasible"}.issubset(cols)
    keys = {tuple(row[cols.index(k)] for k in KEY) for row in p["rows"]}
    assert len(keys) == 50848
    reporting = json.loads((ROOT / "data/reporting/reporting_metadata.json").read_text())
    assert meta["interval_policy_version"] == reporting["interval_policy_version"]
    assert meta["interval_policy_sha256"] == reporting["interval_policy_sha256"]
    for name in ("historical", "holidays"):
        assert len(json.loads((data / f"{name}.json").read_text())["rows"]) == meta["export_row_counts"][name]


def test_static_paths_and_no_local_paths_in_public_assets():
    app = ROOT / "dashboards/app"
    assert "base:'/nyc-holidaypulse/'" in (app / "vite.config.ts").read_text()
    if not (app / "dist/index.html").exists():
        return
    html = (app / "dist/index.html").read_text()
    assert '/nyc-holidaypulse/assets/' in html
    for path in (app / "dist").rglob("*"):
        if path.is_file() and path.suffix in (".html", ".json", ".css", ".js"):
            raw = path.read_text(encoding="utf-8").lower()
            assert "c:\\users\\" not in raw and "d:\\data analyst" not in raw


def test_publication_document_links_and_figures_exist():
    paths = [ROOT / "README.md", ROOT / "docs/PROJECT_ARCHITECTURE.md",
             ROOT / "docs/PUBLICATION_READINESS.md", ROOT / "reports/NYC_HOLIDAYPULSE_CASE_STUDY.md",
             ROOT / "reports/PORTFOLIO_SUMMARY.md"]
    for path in paths:
        body = path.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)]+)\)", body):
            if target.startswith(("http://", "https://", "#")):
                continue
            assert (path.parent / target.split("#", 1)[0]).exists(), (path, target)
    figures = {path.name for path in (ROOT / "reports/portfolio_figures").glob("*.png")}
    assert {
        "baseline_champion.png",
        "protocol_comparison.png",
        "rockefeller_december.png",
        "rockefeller_forecast_miss.png",
        "thanksgiving_demand.png",
    } <= figures
