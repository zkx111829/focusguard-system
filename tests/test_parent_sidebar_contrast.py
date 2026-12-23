from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ParentSidebarContrastTests(unittest.TestCase):
    def test_parent_sidebar_has_medium_depth_and_stronger_text(self):
        html = (ROOT / 'templates' / 'parent_base.html').read_text(encoding='utf-8')
        self.assertIn('.sidebar::before', html)
        self.assertIn('rgba(48,88,112,.38)', html)
        self.assertIn('rgba(255,255,255,.9)', html)
        self.assertIn('rgba(255,255,255,.64)', html)

    def test_parent_home_iframe_does_not_reserve_blank_height(self):
        html = (ROOT / 'templates' / 'parent_base.html').read_text(encoding='utf-8')
        self.assertIn(
            '.content-wrap iframe{width:100%;min-height:100%;border:none;display:none',
            html,
        )
        self.assertIn('.content-wrap iframe.show{display:block}', html)
        self.assertIn('padding:20px 24px 26px', html)

    def test_eye_tracking_is_removed_from_parent_module(self):
        html = (ROOT / 'templates' / 'parent_base.html').read_text(encoding='utf-8')
        self.assertNotIn('/eye-tracking-content', html)
        self.assertNotIn('fgEyeStart', html)
        self.assertNotIn('api/eye-tracking', html)
        self.assertNotIn('mediapipe', html.lower())


if __name__ == '__main__':
    unittest.main()
