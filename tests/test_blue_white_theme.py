from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
THEMED_PAGES = (
    'achievement.html',
    'calendar.html',
    'statistics.html',
    'export.html',
    'assessment.html',
    'knowledge.html',
    'consult.html',
    'emotion.html',
    'ai-assessment.html',
)


class BlueWhiteThemeTests(unittest.TestCase):
    def test_shared_theme_is_loaded_by_content_pages(self):
        for filename in THEMED_PAGES:
            html = (ROOT / 'templates' / filename).read_text(encoding='utf-8')
            self.assertIn('blue-white-theme.css', html, filename)

    def test_theme_uses_blue_white_design_tokens(self):
        css = (ROOT / 'static' / 'css' / 'blue-white-theme.css').read_text(encoding='utf-8')
        self.assertIn('--fg-navy:', css)
        self.assertIn('--fg-cyan:', css)
        self.assertIn('--fg-surface:', css)
        self.assertIn('.achievement-card.unlocked', css)
        self.assertIn('.day-cell.trained', css)
        self.assertIn('.stat-cards .stat-card', css)


if __name__ == '__main__':
    unittest.main()
