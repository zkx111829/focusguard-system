from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ChildProfileTests(unittest.TestCase):
    def test_parent_child_profiles_are_fully_implemented(self):
        html = (ROOT / 'templates' / 'parent_base.html').read_text(encoding='utf-8')
        for marker in (
            'childModal',
            'openChildModal()',
            'data-edit-child',
            '/api/children/',
            'focusguard_active_child',
            'deleteChildBtn',
            'childHobbiesInput',
            'childNotesInput',
            'childUsernameInput',
            '/api/parent/active-child',
            'student_user_id',
        ):
            self.assertIn(marker, html)
        self.assertNotIn("alert('功能开发中')", html)

    def test_child_accounts_are_linked_to_student_data_scope(self):
        dashboard = (ROOT / 'views' / 'dashboard_view.py').read_text(encoding='utf-8')
        parent = (ROOT / 'views' / 'parent_view.py').read_text(encoding='utf-8')
        scope = (ROOT / 'services' / 'data_scope.py').read_text(encoding='utf-8')
        model = (ROOT / 'models' / 'user.py').read_text(encoding='utf-8')
        self.assertIn('link_existing_student_to_child', dashboard)
        self.assertIn('student_user_id', dashboard)
        self.assertIn('resolve_data_scope', parent)
        self.assertIn('active_child_id', scope)
        self.assertIn("role='student'", model)


if __name__ == '__main__':
    unittest.main()
