from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class CalendarDashboardTests(unittest.TestCase):
    def test_calendar_uses_real_records_and_day_details(self):
        html = (ROOT / 'templates' / 'calendar.html').read_text(encoding='utf-8')
        for marker in (
            '/api/statistics/dashboard',
            'calendarGrid',
            'dayModal',
            'goalRing',
            'todayMoodGrid',
            'renderMonthStats',
            'quick-training',
        ):
            self.assertIn(marker, html)

    def test_calendar_no_longer_reads_training_records_from_local_storage(self):
        html = (ROOT / 'templates' / 'calendar.html').read_text(encoding='utf-8')
        self.assertNotIn("localStorage.getItem('focusguard_training_data')", html)
        self.assertIn('blue-white-theme.css', html)


if __name__ == '__main__':
    unittest.main()
