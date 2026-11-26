# Implemented architecture

NYC HolidayPulse is a local, reproducible historical analysis with a static browser presentation. No operational API, database server or cloud training service is implemented.

```mermaid
flowchart LR
  TLC[Official TLC monthly yellow Parquet] --> A[download_tlc.py<br/>SHA-256 manifest]
  MTA[Official MTA SoQL station/hour] --> B[download_mta.py<br/>query and response log]
  A --> C[DuckDB airport zone/date aggregation]
  B --> D[MTA station/day aggregation]
  C --> V[validate_sources.py<br/>schema, coverage, keys, lineage]
  D --> V
  V --> T[Processed daily targets<br/>Parquet]
  T --> E[phase3_eda.py<br/>analysis tables and figures]
  T --> F[build_forecast_features.py<br/>origin and availability policies]
  F --> G[Phase 5 seasonal baselines<br/>2024 benchmark policy]
  F --> H[Phase 6 advanced models<br/>2024 champion policy]
  G --> I[Historical 2025 comparisons]
  H --> I
  I --> J[Corrected availability_v2<br/>residual intervals and alerts]
  J --> K[Phase 8 reporting facts<br/>keyed forecasts, actuals, holidays]
  K --> L[build_dashboard_data.py<br/>deterministic JSON and SHA-256]
  L --> M[React + TypeScript + Recharts<br/>static five-page dashboard]
  K --> N[build_portfolio_assets.py<br/>metric manifest and figures]
```

The forecast join key is `protocol, series_id, forecast_origin, horizon, target_date`; holiday membership is one-to-many and remains separate to prevent duplicated KPI denominators. The reporting layer has 8 series, 11,688 historical actual rows, 50,848 point/uncertainty/planning rows and 19,376 holiday membership rows. `src/validate_forecast_reporting.py` and `tests/` check the reporting joins and policy. The browser exporter writes only presentation fields; full fit dates, reference dates and source lineage remain in local Parquet and source manifests. `metadata.json` records policy hashes, row counts and data-file checksums. [Reporting model](REPORTING_DATA_MODEL.md) · [source audit](DATA_SOURCE_AUDIT.md) · [export contract](FORECAST_EXPORT_CONTRACT.md)

Raw source records, generated Parquet and model binaries are ignored by Git. The static app's public JSON is a derived retrospective snapshot, with no raw trip records or credentials. GitHub Pages receives only the Vite `dist` directory when its manually triggered workflow is explicitly authorized.
