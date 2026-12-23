from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class FaviconTests(unittest.TestCase):
    def test_favicon_exists_and_is_routed(self):
        favicon = ROOT / 'static' / 'favicon.ico'
        self.assertTrue(favicon.exists())
        content = favicon.read_bytes()
        self.assertGreater(len(content), 1000)
        self.assertEqual(content[:4], b'\x00\x00\x01\x00')

        source = (ROOT / 'focusguard.py').read_text(encoding='utf-8')
        self.assertIn("@app.route('/favicon.ico')", source)
        self.assertIn("send_static_file('favicon.ico')", source)


if __name__ == '__main__':
    unittest.main()
