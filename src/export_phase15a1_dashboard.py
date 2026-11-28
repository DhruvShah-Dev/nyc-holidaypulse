"""Export compact, read-only dashboard summaries from frozen evaluation artifacts."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/forecasts/evaluation_2026/v1"
OUT = ROOT / "dashboards/app/public/data/simulation_2026.json"
OLD = ROOT / "dashboards/app/public/data/forecasts.json"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def aggregate(frame: pd.DataFrame, keys: list[str]) -> list[dict]:
    scored = frame.loc[frame.eval_status.eq("scored") & frame.actual.notna() & frame.prediction.notna()].copy()
    scored["absolute_error"] = (scored.prediction - scored.actual).abs()
    scored["squared_error"] = (scored.prediction - scored.actual) ** 2
    scored["signed_error"] = scored.prediction - scored.actual
    grouped = scored.groupby(keys, dropna=False, sort=True).agg(
        n=("actual", "size"), absolute_error_sum=("absolute_error", "sum"),
        actual_sum=("actual", "sum"), squared_error_sum=("squared_error", "sum"),
        signed_error_sum=("signed_error", "sum"),
    ).reset_index()
    return grouped.to_dict("records")


def main() -> None:
    policy = json.loads((SOURCE / "evaluation_policy.json").read_text())
    checks = json.loads((SOURCE / "validation_checks.json").read_text())
    assert sha(SOURCE / "evaluation_policy.json") == checks["policy_sha256"]
    assert sha(SOURCE / "historical_simulation_predictions.parquet") == checks["prediction_rows_sha256"]
    rows = pd.read_parquet(SOURCE / "historical_simulation_predictions.parquet")
    selected = rows.loc[rows.is_selected].copy()
    selected["family"] = selected.source_category.map({"airport_yellow_taxi": "airport", "subway_station": "subway"})
    selected["month"] = selected.target_date.astype(str).str.slice(0, 7)
    selected["eligible"] = selected.label_eligible.fillna(False)
    summary = {
        "lineage": {"policy_sha256": checks["policy_sha256"], "predictions_sha256": checks["prediction_rows_sha256"],
                    "matched_rows_sha256": sha(SOURCE / "matched_benchmark_rows.parquet"), "export_version": "phase15a1-v1"},
        "periods": policy["period"], "protocols": policy["protocols"],
        "primary": aggregate(selected.loc[selected.horizon.eq(7)], ["protocol", "family"]),
        "series": aggregate(selected.loc[selected.horizon.eq(7)], ["protocol", "family", "series_id"]),
        "horizons": aggregate(selected, ["protocol", "family", "horizon"]),
        "monthly": aggregate(selected.loc[selected.horizon.eq(7)], ["protocol", "family", "month"]),
        "coverage": selected.loc[selected.horizon.eq(7)].groupby(["protocol", "family"], sort=True).agg(
            total=("eval_status", "size"), scored=("eval_status", lambda x: int(x.eq("scored").sum())),
            ineligible=("eligible", lambda x: int((~x).sum())),
            preflight_rejected=("preflight_status", lambda x: int((x != "issue_feasible").sum())),
        ).reset_index().to_dict("records"),
        "benchmarks": pd.read_csv(SOURCE / "matched_benchmark_comparison.csv").fillna("").to_dict("records"),
    }
    old = json.loads(OLD.read_text())
    historical = pd.DataFrame(old["rows"], columns=old["columns"])
    historical = historical.loc[historical.target_split.eq("test") & historical.target_date.str.startswith("2025")
                                & historical.horizon.eq(7) & historical.point_issue_feasible]
    historical = historical.loc[historical.actual.notna() & historical.prediction.notna()].copy()
    historical["family"] = historical.source_category.map({"airport_yellow_taxi": "airport", "subway_station": "subway"})
    historical["absolute_error"] = (historical.prediction - historical.actual).abs()
    summary["comparison_2025"] = historical.groupby(["protocol", "family"], sort=True).agg(
        n=("actual", "size"), absolute_error_sum=("absolute_error", "sum"), actual_sum=("actual", "sum")
    ).reset_index().to_dict("records")
    actual = {(r["protocol"], r["family"]): 100 * r["absolute_error_sum"] / r["actual_sum"] for r in summary["primary"]}
    for pair, expected in {("recent_data", "airport"): 15.25, ("recent_data", "subway"): 8.68,
                           ("publication_aware", "airport"): 18.82, ("publication_aware", "subway"): 9.07}.items():
        assert round(actual[pair], 2) == expected, (pair, actual[pair])
    OUT.write_text(json.dumps(summary, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {OUT.stat().st_size} bytes; reconciled 4 primary WAPEs")


if __name__ == "__main__":
    main()
