from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class FamilyMessageTests(unittest.TestCase):
    def test_parent_message_center_has_send_and_read_status(self):
        html = (ROOT / 'templates' / 'family-messages.html').read_text(encoding='utf-8')
        for marker in (
            '/api/family/messages',
            'messageForm',
            'messageType',
            'messageContent',
            'quick-template',
            'unreadMessages',
            'readMessages',
            'deleteMessage',
        ):
            self.assertIn(marker, html)

    def test_child_focus_plan_receives_family_message(self):
        html = (ROOT / 'templates' / 'focus-plan.html').read_text(encoding='utf-8')
        model = (ROOT / 'models' / 'family_message.py').read_text(encoding='utf-8')
        view = (ROOT / 'views' / 'parent_view.py').read_text(encoding='utf-8')
        base = (ROOT / 'templates' / 'parent_base.html').read_text(encoding='utf-8')
        self.assertIn('/api/family/messages/latest', html)
        self.assertIn('readFamilyMessage', html)
        self.assertIn('CREATE TABLE IF NOT EXISTS family_messages', model)
        self.assertIn("@content_bp.route('/api/family/messages/latest')", view)
        self.assertIn('/family-messages-content', base)


if __name__ == "__main__":
    unittest.main()
