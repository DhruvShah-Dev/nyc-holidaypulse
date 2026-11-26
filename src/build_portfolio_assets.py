"""Rebuild checked portfolio metrics and figures from frozen reporting artifacts."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REPORTING = ROOT / "data/reporting"
OUT = ROOT / "reports/portfolio_figures"
KEY = ["protocol", "series_id", "forecast_origin", "horizon", "target_date"]


def metric(name, value, unit, table, filters, numerator, denominator, population):
    return dict(name=name, value=round(float(value), 8), unit=unit, source_table=table,
                filters=filters, numerator=round(float(numerator), 8) if numerator is not None else None,
                denominator=round(float(denominator), 8) if denominator is not None else None,
                population=population, computation_version="phase10_v1_reporting_availability_v2")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    f = pd.read_parquet(REPORTING / "fact_historical_forecasts.parquet")
    u = pd.read_parquet(REPORTING / "fact_forecast_uncertainty.parquet")
    d = pd.read_parquet(REPORTING / "fact_historical_demand.parquet")
    series = pd.read_parquet(REPORTING / "dim_series.parquet")
    h = pd.read_parquet(REPORTING / "holiday_forecast_analysis.parquet")
    assert len(series) == 8 and len(f) == len(u) == 50848 and not f.duplicated(KEY).any()
    joined = f.merge(u[KEY + ["lower_90", "upper_90"]], on=KEY, validate="one_to_one")
    test = joined[(joined.target_split == "test") & (joined.horizon == 7)]
    metrics = [metric("target_series", len(series), "series", "dim_series.parquet", {}, len(series), None, "4 airport trip flows and 4 station complexes")]
    for protocol in ("recent_data", "publication_aware"):
        for category in ("airport_yellow_taxi", "subway_station"):
            subset = test[(test.protocol == protocol) & (test.source_category == category)]
            for eligible in (False, True):
                rows = subset[subset.point_issue_feasible] if eligible else subset
                num = (rows.actual - rows.prediction).abs().sum()
                den = rows.actual.sum()
                tag = "eligible" if eligible else "all_rows"
                filters = dict(protocol=protocol, target_split="test", year=2025, horizon=7, source_category=category, point_issue_feasible=eligible)
                metrics.append(metric(f"wape_{protocol}_{category}_{tag}_h7_2025", num / den * 100, "percent", "fact_historical_forecasts.parquet", filters, num, den, f"{len(rows)} forecasts; one forecast per series and target date; {tag}"))
                if eligible:
                    available = rows[rows.lower_90.notna() & rows.upper_90.notna()]
                    hits = ((available.actual >= available.lower_90) & (available.actual <= available.upper_90)).sum()
                    metrics.append(metric(f"coverage90_{protocol}_{category}_eligible_h7_2025", hits / len(available) * 100, "percent", "fact_historical_forecasts.parquet + fact_forecast_uncertainty.parquet", filters | {"bounds": "available"}, hits, len(available), f"{len(available)} issue-feasible forecasts with available corrected 90% bounds"))
    metrics += [metric("test_issue_infeasible", (~joined[joined.target_split.eq("test")].point_issue_feasible).sum(), "forecast rows", "fact_historical_forecasts.parquet", {"target_split": "test"}, (~joined[joined.target_split.eq("test")].point_issue_feasible).sum(), None, "all 2025 horizons"),
                metric("test_missing_intervals", joined[joined.target_split.eq("test")].lower_90.isna().sum(), "forecast rows", "fact_forecast_uncertainty.parquet", {"target_split": "test"}, joined[joined.target_split.eq("test")].lower_90.isna().sum(), None, "all 2025 horizons")]
    source_meta = json.loads((REPORTING / "reporting_metadata.json").read_text())
    manifest = {"version": "phase10_v1", "source_interval_policy": source_meta["interval_policy_version"],
                "source_interval_policy_sha256": source_meta["interval_policy_sha256"],
                "frozen_champion_sha256": source_meta["frozen_champion_sha256"], "metrics": metrics}
    (ROOT / "reports/PORTFOLIO_METRICS.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": "white"})
    def save(name, note):
        plt.figtext(.01, .015, note, fontsize=8, color="#555")
        plt.tight_layout(rect=(0, .045, 1, 1))
        plt.savefig(OUT / name, dpi=160)
        plt.close()

    # Thanksgiving daily demand uses recorded counts, one panel per unit.
    hist = d[(d.target_date >= "2025-11-20") & (d.target_date <= "2025-12-04") & (d.coverage_status.eq("complete") | (d.source.eq("MTA") & d.actual_demand.notna()))]
    fig, axes = plt.subplots(2, 1, figsize=(10, 6.5), sharex=True)
    for ax, ids, ylabel in [(axes[0], ["jfk_pickup", "lga_pickup"], "Yellow-taxi trips/day"), (axes[1], ["mta_225", "mta_611"], "Estimated entries/day")]:
        for sid in ids:
            x = hist[hist.series_id.eq(sid)].sort_values("target_date")
            ax.plot(x.target_date, x.actual_demand, marker="o", ms=2, label=sid.replace("_", " "))
        ax.axvline(pd.Timestamp("2025-11-27"), linestyle="--", color="#c77b32", label="Thanksgiving")
        ax.set_ylabel(ylabel); ax.legend(ncol=3, fontsize=8); ax.grid(alpha=.2)
    axes[0].set_title("Observed demand around Thanksgiving 2025")
    axes[1].set_xlabel("Target date")
    save("thanksgiving_demand.png", "Source: Phase 8 historical demand fact; TLC yellow trips and MTA estimated station entries. Separate axes/units.")

    rock = d[d.series_id.eq("mta_225") & d.target_date.between("2025-12-01", "2025-12-25")]
    plt.figure(figsize=(10, 3.7)); plt.plot(rock.target_date, rock.actual_demand, color="#198f8a", marker="o", ms=3)
    plt.title("Rockefeller Center entries, December 1–25, 2025"); plt.xlabel("Date"); plt.ylabel("Estimated entries/day"); plt.grid(alpha=.2)
    save("rockefeller_december.png", "Source: Phase 8 historical demand fact, MTA station complex 225; entries are not visitor counts.")

    comp = pd.read_parquet(ROOT / "data/forecasts/advanced/selected_comparison_predictions.parquet")
    comp = comp.merge(f[KEY + ["point_issue_feasible"]], on=KEY, validate="many_to_one")
    comp = comp[comp.target_split.eq("test") & comp.protocol.eq("publication_aware") & comp.horizon.eq(7) & comp.point_issue_feasible & comp.label_eligible]
    comp = comp.assign(err=(comp.actual - comp.prediction).abs())
    perf = comp.groupby(["source_category", "comparison_type"]).agg(err=("err", "sum"), actual=("actual", "sum"))
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    cats = ["airport_yellow_taxi", "subway_station"]
    for i, typ in enumerate(["frozen_baseline", "selected_champion"]):
        vals = [100 * perf.loc[(c, typ), "err"] / perf.loc[(c, typ), "actual"] for c in cats]
        ax.bar([0+i*.36, 1+i*.36], vals, width=.34, label=typ.replace("_", " "))
    ax.set_xticks([.18, 1.18], ["Airport taxi trips", "Subway entries"]); ax.set_ylabel("WAPE (%)"); ax.set_title("2025 eligible horizon-7 error: frozen baseline vs champion, Protocol B"); ax.legend(); ax.set_ylim(0, 12)
    save("baseline_champion.png", "Source: matched Phase 6 comparison predictions + Phase 8 issue-feasibility; WAPE pooled within each unit family.")

    case = joined[(joined.protocol.eq("recent_data")) & joined.series_id.eq("mta_225") & joined.horizon.eq(7) & joined.target_date.between("2025-11-28", "2025-12-08")].sort_values("target_date")
    fig, ax = plt.subplots(figsize=(9, 3.8)); ax.fill_between(case.target_date, case.lower_90, case.upper_90, color="#a7d9d3", alpha=.6, label="Corrected 90% interval")
    ax.plot(case.target_date, case.actual, color="#13233a", marker="o", label="Observed"); ax.plot(case.target_date, case.prediction, color="#198f8a", marker="o", label="Forecast")
    ax.axvline(pd.Timestamp("2025-12-04"), color="#c55554", linestyle="--", label="Documented miss"); ax.set_title("Rockefeller Center: a large forecast miss in its historical context"); ax.set_ylabel("Estimated entries/day"); ax.set_xlabel("Target date"); ax.legend(ncol=2, fontsize=8); ax.grid(alpha=.2)
    save("rockefeller_forecast_miss.png", "Source: Phase 8 point and corrected v2 interval facts; Protocol A, horizon 7, issue date = target − 6 days.")

    fig, ax = plt.subplots(figsize=(7.5, 3.7))
    vals = []
    for proto in ("recent_data", "publication_aware"):
        for cat in cats:
            row = next(x for x in metrics if x["name"] == f"wape_{proto}_{cat}_eligible_h7_2025")
            vals.append(row["value"])
    ax.bar(range(4), vals, color=["#198f8a", "#7da9a5", "#c47d2b", "#e0ad6c"])
    ax.set_xticks(range(4), ["A airport", "A station", "B airport", "B station"]); ax.set_ylabel("WAPE (%)"); ax.set_title("Protocol A/B: 2025 eligible horizon-7 error"); ax.set_ylim(0, 12)
    save("protocol_comparison.png", "Source: Phase 8 forecast fact; protocols differ in assumed availability and selected model mix; comparison is not causal.")
    print(json.dumps({"metrics": len(metrics), "figures": 5, "manifest": str(ROOT / "reports/PORTFOLIO_METRICS.json")}))


if __name__ == "__main__":
    main()
