from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ParentGoalTests(unittest.TestCase):
    def test_family_goal_page_has_progress_and_history(self):
        html = (ROOT / 'templates' / 'parent-goals.html').read_text(encoding='utf-8')
        for marker in (
            '/api/parent/goals',
            'goalForm',
            'currentProgress',
            'goal-ring',
            'historyList',
            'archiveGoal',
            'target_sessions',
            'target_average',
        ):
            self.assertIn(marker, html)

    def test_family_goal_backend_uses_database_progress(self):
        view = (ROOT / 'views' / 'parent_view.py').read_text(encoding='utf-8')
        model = (ROOT / 'models' / 'family_goal.py').read_text(encoding='utf-8')
        base = (ROOT / 'templates' / 'parent_base.html').read_text(encoding='utf-8')
        self.assertIn("@content_bp.route('/api/parent/goals'", view)
        self.assertIn("goal['progress']", view)
        self.assertIn('CREATE TABLE IF NOT EXISTS family_goals', model)
        self.assertIn('/parent-goals-content', base)


if __name__ == "__main__":
    unittest.main()
