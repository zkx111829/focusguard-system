from pathlib import Path
import unittest

from utils.reports import ReportGenerator


ROOT = Path(__file__).resolve().parents[1]


class ReportCenterTests(unittest.TestCase):
    def test_report_page_uses_real_data_and_exports(self):
        html = (ROOT / 'templates' / 'export.html').read_text(encoding='utf-8')
        for marker in (
            '/api/statistics/dashboard',
            '/api/statistics/export',
            'reportChart',
            'ability-list',
            'record-table',
            'csvBtn',
            'jsonBtn',
            'emptyRefreshBtn',
            'reportRadar',
            'goalSessionsInput',
            'copyBtn',
            'typeSelect',
        ):
            self.assertIn(marker, html)
        self.assertNotIn("localStorage.getItem('focusguard_training_data')", html)
        self.assertNotIn('loadDemoReport', html)
        self.assertNotIn('createDemoRecords', html)
        parent = (ROOT / 'templates' / 'parent_base.html').read_text(encoding='utf-8')
        self.assertIn("frame.src = src + (src.includes('?')", parent)

    def test_pdf_report_is_generated_with_summary_and_details(self):
        records = [
            {'scene_type': 'schulte', 'score': 78, 'duration': 120, 'created_at': '2026-11-28 10:00:00'},
            {'scene_type': 'anti', 'score': 82, 'duration': 180, 'created_at': '2026-11-29 10:00:00'},
            {'scene_type': 'exec', 'score': 75, 'duration': 150, 'created_at': '2026-11-29 18:00:00'},
        ]
        statistics = [
            {'scene_type': 'schulte', 'total_count': 1, 'avg_score': 78, 'best_score': 78, 'total_duration': 120},
            {'scene_type': 'anti', 'total_count': 1, 'avg_score': 82, 'best_score': 82, 'total_duration': 180},
            {'scene_type': 'exec', 'total_count': 1, 'avg_score': 75, 'best_score': 75, 'total_duration': 150},
        ]
        pdf = ReportGenerator.generate_training_report(
            {'child_name': '测试学员', 'child_age': 8},
            records,
            statistics,
        )
        content = pdf.getvalue()
        self.assertTrue(content.startswith(b'%PDF'))
        self.assertGreater(len(content), 5_000)


if __name__ == '__main__':
    unittest.main()
