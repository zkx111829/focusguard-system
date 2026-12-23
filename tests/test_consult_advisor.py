from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ConsultAdvisorTests(unittest.TestCase):
    def test_consult_page_uses_safe_local_advisor_features(self):
        html = (ROOT / 'templates' / 'consult.html').read_text(encoding='utf-8')
        for marker in (
            '/api/consult/advisor',
            'focusguard_consult_messages_v2',
            'related_articles',
            'manualReferralBtn',
            'imageDescription',
            'recordBtn',
            'risk_level',
        ):
            self.assertIn(marker, html)
        self.assertNotIn('ALIYUN_API_KEY', html)
        self.assertNotIn('sk-', html)

    def test_backend_advisor_has_topics_and_urgent_gate(self):
        source = (ROOT / 'views' / 'parent_view.py').read_text(encoding='utf-8')
        self.assertIn("@content_bp.route('/api/consult/advisor'", source)
        self.assertIn("risk_level = 'urgent'", source)
        for topic in ('homework', 'attention', 'emotion', 'school', 'medication', 'screen'):
            self.assertIn(f"'id': '{topic}'", source)


if __name__ == '__main__':
    unittest.main()
