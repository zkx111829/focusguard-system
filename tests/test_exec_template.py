from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ExecTemplateTests(unittest.TestCase):
    def test_exec_training_contains_advanced_control_tasks(self):
        html = (ROOT / 'templates' / 'exec.html').read_text(encoding='utf-8')
        required = (
            '规则切换',
            '停止信号',
            'switchTimes',
            'noGoErrors',
            'switchEvery',
            'colorReverse',
            'shapeReverse',
            "mode:'compare'",
            "mode:'sequence'",
            "mode:'direction'",
            '/api/save-training',
        )
        for marker in required:
            self.assertIn(marker, html)
        self.assertNotIn('<div class="launch-anim"', html)


if __name__ == '__main__':
    unittest.main()
