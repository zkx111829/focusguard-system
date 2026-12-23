from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class MusicPlayerCollapseTests(unittest.TestCase):
    def test_music_player_collapse_is_available_across_layouts(self):
        for filename in ('base.html', 'parent_base.html', 'anti.html'):
            html = (ROOT / 'templates' / filename).read_text(encoding='utf-8')
            self.assertIn('fgCollapseBtn', html, filename)
            self.assertIn('fgCurrentTrack', html, filename)
            self.assertIn('focusguard_music_collapsed', html, filename)
            self.assertIn('.fg-player-float.collapsed', html, filename)


if __name__ == '__main__':
    unittest.main()
