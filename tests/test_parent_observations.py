from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ParentObservationTests(unittest.TestCase):
    def test_parent_observation_page_has_full_workflow(self):
        html = (ROOT / 'templates' / 'parent-observations.html').read_text(encoding='utf-8')
        for marker in (
            '/api/parent/observations',
            'observationForm',
            'behaviorType',
            'severityInput',
            'triggerInput',
            'responseInput',
            'outcomeSelect',
            'recordList',
            'exportBtn',
        ):
            self.assertIn(marker, html)

    def test_parent_observation_backend_uses_database_model(self):
        view = (ROOT / 'views' / 'parent_view.py').read_text(encoding='utf-8')
        model = (ROOT / 'models' / 'observation.py').read_text(encoding='utf-8')
        base = (ROOT / 'templates' / 'parent_base.html').read_text(encoding='utf-8')
        self.assertIn("@content_bp.route('/api/parent/observations'", view)
        self.assertIn('CREATE TABLE IF NOT EXISTS parent_observations', model)
        self.assertIn('/parent-observations-content', base)


if __name__ == '__main__':
    unittest.main()
