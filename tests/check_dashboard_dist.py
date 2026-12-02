"""Fail release validation when the static artifact contains unexpected files."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'dashboards/app/dist'
EXPECTED_DATA = {'baseline_comparison.json', 'build_info.json', 'forecasts.json',
                 'historical.json', 'holidays.json', 'metadata.json', 'series.json',
                 'simulation_2026.json', 'phase16_holidays.json', 'prospective_latest.json'} | {
                     f'phase16_2026_h{h}.json' for h in range(1, 8)}

if not (DIST / 'index.html').is_file():
    raise SystemExit('Build output missing: run npm run build first')
files = {path.relative_to(DIST).as_posix() for path in DIST.rglob('*') if path.is_file()}
allowed = {'index.html'} | {f'data/{name}' for name in EXPECTED_DATA}
unexpected = sorted(name for name in files if name not in allowed and
                    not (name.startswith('assets/') and name.endswith(('.js', '.css'))))
if unexpected or {f'data/{name}' for name in EXPECTED_DATA} - files:
    raise SystemExit(f'Unexpected or missing deployment files: {unexpected}; missing: {sorted(allowed-files)}')
if any(name.endswith('.map') for name in files):
    raise SystemExit('Source maps must not be published')
print(f'Production artifact allowlist passed: {len(files)} files')
