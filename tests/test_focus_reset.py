from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class FocusResetTests(unittest.TestCase):
    def test_focus_reset_contains_recovery_workflow_and_history(self):
        html = (ROOT / 'templates' / 'focus-reset.html').read_text(encoding='utf-8')
        for marker in (
            'triggerGrid',
            'actionInput',
            'timerRing',
            'focusguard_reset_history',
            'weekResets',
            'completeReset',
        ):
            self.assertIn(marker, html)

    def test_focus_reset_is_linked_from_navigation_and_plan(self):
        base = (ROOT / 'templates' / 'base.html').read_text(encoding='utf-8')
        plan = (ROOT / 'templates' / 'focus-plan.html').read_text(encoding='utf-8')
        routes = (ROOT / 'focusguard.py').read_text(encoding='utf-8')
        self.assertIn('/focus-reset-content', base)
        self.assertIn('/focus-reset-content', plan)
        self.assertIn("'/focus-reset-content'", routes)


if __name__ == '__main__':
    unittest.main()
