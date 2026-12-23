from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class AuthLayoutTests(unittest.TestCase):
    def test_login_and_register_use_filled_split_layout(self):
        login = (ROOT / 'templates' / 'login.html').read_text(encoding='utf-8')
        register = (ROOT / 'templates' / 'register.html').read_text(encoding='utf-8')
        css = (ROOT / 'static' / 'css' / 'auth.css').read_text(encoding='utf-8')
        self.assertIn('auth-shell', login)
        self.assertIn('brand-panel', login)
        self.assertIn('auth-shell register-mode', register)
        self.assertIn('grid-template-columns: minmax(0, 1.06fr) minmax(440px, 0.94fr)', css)
        self.assertIn(
            'grid-template-columns: minmax(360px, 0.82fr) minmax(540px, 1.18fr)',
            css,
        )
        self.assertIn('@media (max-width: 980px)', css)


if __name__ == '__main__':
    unittest.main()
