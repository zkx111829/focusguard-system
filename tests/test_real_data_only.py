from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class RealDataOnlyTests(unittest.TestCase):
    def test_dashboard_and_export_have_no_demo_generators(self):
        for name in ('statistics.html', 'export.html'):
            html = (ROOT / 'templates' / name).read_text(encoding='utf-8')
            for forbidden in (
                'generateDemoRecords',
                'createDemoRecords',
                'loadDemoReport',
                '示例学员',
                '基于统计模拟',
            ):
                self.assertNotIn(forbidden, html)

    def test_assessment_and_achievements_use_database_api(self):
        for name in ('ai-assessment.html', 'achievement.html'):
            html = (ROOT / 'templates' / name).read_text(encoding='utf-8')
            self.assertIn('/api/statistics/dashboard', html)
            self.assertNotIn('focusguard_training_data', html)
            self.assertNotIn('peerAvg', html)

    def test_face_detection_does_not_return_random_mock(self):
        service = (ROOT / 'services' / 'face_service.py').read_text(encoding='utf-8')
        view = (ROOT / 'views' / 'ai_view.py').read_text(encoding='utf-8')
        self.assertNotIn('def mock_result', service)
        self.assertNotIn("'source': 'mock'", view)
        self.assertNotIn('mock_result()', view)

    def test_training_modules_post_to_real_save_endpoint(self):
        schulte = (ROOT / 'templates' / 'schulte.html').read_text(encoding='utf-8')
        math = (ROOT / 'templates' / 'math.html').read_text(encoding='utf-8')
        self.assertIn("fetch('/api/save-training'", schulte)
        self.assertIn("fetch('/api/save-training'", math)
        self.assertNotIn('/api/training/save', math)


if __name__ == '__main__':
    unittest.main()
