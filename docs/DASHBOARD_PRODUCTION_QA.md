# Dashboard production QA

Environment: Windows, Node 22, Playwright Chromium, Vite production build served by `vite preview` at `http://127.0.0.1:4173/nyc-holidaypulse/`. The Browser plugin was unavailable, so the repository's Playwright suite was used. Tested widths: 1440, 820, and 390 px.

The flow under test was: project-root load → 2026 summary → protocol/family/horizon changes → reset → 2025 views and historical demand → prospective empty state → refresh. The missing-group test intercepted the 2026 JSON response and removed one primary group; the remaining view stayed readable without `NaN` or `Infinity`.

| Check | Result |
|---|---|
| Page identity, content, no framework overlay | Passed in Chromium |
| Initial JSON scope | Only `simulation_2026.json` requested |
| Base-path assets and refresh | Passed at all three widths |
| Five 2025 analysis views, historical and prospective contexts | Passed at all three widths |
| Reset, keyboard skip link and methodology control | Passed at all three widths |
| Browser page errors and console errors on normal flows | None observed |
| axe WCAG 2 A/AA and 2.1 A/AA tags, four contexts | Passed at all three widths after contrast fixes |
| Missing primary metric group | Unavailable state, other panels retained |
| Long benchmark table on narrow viewport | Horizontal scroll region with keyboard focus; reviewed screenshot |

The existing tests save screenshots in `dashboards/screenshots/phase15a1/`. The 2026 screenshot set was refreshed. Manual screenshot review found crowded series labels and a narrow benchmark table; shortened chart labels and a scrollable, labeled table were applied. axe found low-contrast KPI captions and 2025 panel labels; their text colors were darkened and the automated audit passed. Chart containers have text names, controls have labels, loading/errors use live status/alert roles, focus is visible, and mobile navigation is exercised. The automated audit does not certify full WCAG compliance or screen-reader chart comprehension. Touch target and reduced-motion checks need a dedicated manual audit.
