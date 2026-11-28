# Phase 15A.1 performance review

Local Chromium measurements use the Vite development server and Playwright's desktop, tablet and mobile projects. The default entry changed from the 2025 executive page to the dedicated 2026 historical-simulation page; therefore startup timing figures describe different first screens, while asset counts show the intended context loading policy. Network cache and production hosting may differ.

| Measure | Phase 15A baseline | Phase 15A.1 default 2026 view |
|---|---:|---:|
| JSON transferred at initial view, desktop | 16,272,095 bytes across six assets | 24,703 bytes in one asset |
| JSON decoded body | 16,270,295 bytes | 24,403 bytes |
| JSON parse, desktop | 58 ms forecasts plus 12 ms holidays, 5 ms historical, and under 1 ms each other asset | 0.2 ms simulation summary |
| Snapshot unpack, desktop | 224 ms | No row unpack |
| First visible screen, local browser runs | 1,649 ms desktop | 1,214–1,305 ms desktop; 1,223–1,417 ms tablet; 1,272–1,300 ms mobile. Different default screens, so this is not a controlled speed comparison |
| Main JS, production raw / gzip | 678.02 / 194.64 kB | 681.51 / 195.76 kB |
| Lazy simulation JS, production raw / gzip | none | 10.21 / 3.62 kB |
| Browser JS heap | Baseline not captured | About 18.2–20.5 MB at the initial simulation view in Chromium |

The large 2025 row-level forecast and holiday payloads now load only when 2025 Forecast Evaluation is opened. Historical Demand loads historical, series and metadata assets independently. The 2026 summary is preaggregated from frozen row-level outputs with lineage and reconciliation checks. The JS bundle grew slightly; future splitting of the 2025 chart code and chart-library imports remains useful. The visible-screen timer is an approximation of interactive readiness, not an instrumented time-to-interactive measure. Memory improvement was not measured on equivalent before/after screens, so no improvement claim is made for those measures.
