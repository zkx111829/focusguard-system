from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class StatisticsDashboardTests(unittest.TestCase):
    def test_dashboard_uses_real_data_endpoint_and_multiple_analyses(self):
        html = (ROOT / 'templates' / 'statistics.html').read_text(encoding='utf-8')
        view = (ROOT / 'views' / 'parent_view.py').read_text(encoding='utf-8')
        for marker in (
            '/api/statistics/dashboard',
            'trendChart',
            'radarChart',
            'distributionChart',
            'insightTitle',
            'analytics-table',
            'heatmapGrid',
            'goalRing',
            'comparePrevBtn',
            'recordModal',
            'scoreDistributionChart',
        ):
            self.assertIn(marker, html)
        self.assertIn("@content_bp.route('/api/statistics/dashboard')", view)
        self.assertNotIn("localStorage.getItem('focusguard_training_data')", html)
        self.assertNotIn('generateDemoRecords', html)
        self.assertNotIn('加载演示数据', html)

    def test_training_records_endpoint_has_no_random_fallback(self):
        source = (ROOT / 'views' / 'training_view.py').read_text(encoding='utf-8')
        self.assertNotIn('random.randint', source)
        self.assertNotIn('random.choice', source)
        self.assertNotIn('mock = []', source)


if __name__ == '__main__':
    unittest.main()
