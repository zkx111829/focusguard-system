from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class FocusPlanTests(unittest.TestCase):
    def test_focus_plan_contains_personalized_plan_and_ritual(self):
        html = (ROOT / 'templates' / 'focus-plan.html').read_text(encoding='utf-8')
        for marker in (
            '/api/focus-plan/today',
            '今日训练任务',
            'readinessValue',
            'checklist',
            'breathOrb',
            'intentionInput',
            'start-task',
        ):
            self.assertIn(marker, html)

    def test_focus_plan_is_connected_to_student_navigation(self):
        base = (ROOT / 'templates' / 'base.html').read_text(encoding='utf-8')
        routes = (ROOT / 'focusguard.py').read_text(encoding='utf-8')
        self.assertIn('/focus-plan-content', base)
        self.assertIn("'/focus-plan-content'", routes)


if __name__ == '__main__':
    unittest.main()
