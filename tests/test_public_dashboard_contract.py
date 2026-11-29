"""Dependency-free checks for committed, public dashboard evidence."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PublicDashboardContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.export = json.loads((ROOT / 'dashboards/app/public/data/simulation_2026.json').read_text(encoding='utf-8'))
        cls.metrics = json.loads((ROOT / 'reports/PORTFOLIO_METRICS.json').read_text(encoding='utf-8'))['metrics']

    def test_frozen_2026_horizon_seven_wape(self):
        observed = {(r['protocol'], r['family']): round(100 * r['absolute_error_sum'] / r['actual_sum'], 2)
                    for r in self.export['primary'] if r['n'] > 0 and r['actual_sum'] > 0}
        self.assertEqual(observed, {('recent_data', 'airport'): 15.25, ('recent_data', 'subway'): 8.68,
                                    ('publication_aware', 'airport'): 18.82, ('publication_aware', 'subway'): 9.07})

    def test_2025_issue_feasible_wape(self):
        values = {(r['protocol'], r['family']): round(100 * r['absolute_error_sum'] / r['actual_sum'], 2)
                  for r in self.export['comparison_2025']}
        self.assertEqual(values[('publication_aware', 'airport')], 8.67)
        self.assertEqual(values[('publication_aware', 'subway')], 6.36)
        manifest = {r['name']: r['value'] for r in self.metrics}
        self.assertEqual(round(manifest['wape_publication_aware_airport_yellow_taxi_eligible_h7_2025'], 2), 8.67)
        self.assertEqual(round(manifest['wape_publication_aware_subway_station_eligible_h7_2025'], 2), 6.36)

    def test_historical_export_excludes_prospective_and_intervals(self):
        self.assertEqual(self.export['lineage']['export_version'], 'phase15a1-v1')
        self.assertNotIn('intervals', self.export)
        self.assertFalse(any('rehearsal' in key.lower() or 'prospective' in key.lower() for key in self.export))
        self.assertEqual(self.export['periods']['airport'], ['2026-01-01', '2026-09-30'])

    def test_pages_base_and_manual_dispatch(self):
        vite = (ROOT / 'dashboards/app/vite.config.ts').read_text(encoding='utf-8')
        pages = (ROOT / '.github/workflows/dashboard-pages.yml').read_text(encoding='utf-8')
        self.assertIn("base:'/nyc-holidaypulse/'", vite)
        self.assertIn('workflow_dispatch:', pages)
        self.assertNotIn('  push:', pages)


if __name__ == '__main__':
    unittest.main()
