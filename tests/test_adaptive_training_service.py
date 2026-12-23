import unittest

import services.adaptive_training_service as adaptive_module
from services.adaptive_training_service import AdaptiveTrainingService


class FakeClock:
    def __init__(self, value=100.0):
        self.value = value

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


class AdaptiveTrainingServiceTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.original_monotonic = adaptive_module.time.monotonic
        adaptive_module.time.monotonic = self.clock
        self.service = AdaptiveTrainingService()
        self.service.reset()
        self.start_result = self.service.start(60)
        self.session_id = self.start_result['session_id']

    def tearDown(self):
        self.service.reset()
        adaptive_module.time.monotonic = self.original_monotonic

    def observe(self, focus=85, state='focused', correct=True, confidence=90):
        self.clock.advance(1.0)
        return self.service.observe(self.session_id, {
            'focus_score': focus,
            'confidence': confidence,
            'attention_state': state,
            'face_detected': state not in ('absent', 'calibrating'),
            'performance': {
                'trial_id': f'trial-{self.clock.value}',
                'correct': correct,
                'reaction_ms': 430,
            },
        })

    def test_stable_focus_and_accuracy_upgrade_after_observation_window(self):
        results = []
        for _ in range(9):
            results.append(self.observe())

        result = results[-1]
        self.assertGreaterEqual(result['difficulty'], 3)
        self.assertIn('upgrade', [item['action'] for item in results])
        self.assertEqual(result['metrics']['accuracy'], 100)

    def test_new_session_exposes_multi_input_direction_ratio(self):
        parameters = self.start_result['parameters']

        self.assertEqual(parameters['direction_ratio'], 0.10)
        self.assertIn('response_window_ms', parameters)
        self.assertIn('no_go_ratio', parameters)

    def test_sustained_distraction_lowers_load_and_enters_safe_mode(self):
        for _ in range(4):
            self.observe()
        result = self.observe(focus=28, state='distracted', correct=False)

        self.assertLess(result['difficulty'], 2)
        self.assertEqual(result['action'], 'downgrade')
        self.assertTrue(result['adjusted'])

    def test_calibration_never_changes_difficulty(self):
        for _ in range(12):
            result = self.observe(focus=0, state='calibrating', correct=False)

        self.assertEqual(result['difficulty'], 2)
        self.assertEqual(result['action'], 'wait')

    def test_declining_trend_triggers_predictive_anchor_before_distraction(self):
        result = None
        for focus in (84, 81, 78, 74, 70, 66, 62, 58):
            result = self.observe(focus=focus, state='neutral', correct=True)

        self.assertGreaterEqual(result['forecast']['risk_score'], 62)
        self.assertEqual(result['forecast']['risk_level'], 'high')
        self.assertEqual(result['action'], 'anchor')
        self.assertIn(result['flow']['label'], ('注意力漂移', '过渡区间', '任务偏难', '任务偏易'))

    def test_report_exposes_adjustments_trace_and_score(self):
        for _ in range(9):
            self.observe()
        report = self.service.stop(self.session_id)

        self.assertTrue(report['success'])
        self.assertGreaterEqual(report['summary']['overall_score'], 70)
        self.assertGreaterEqual(len(report['events']), 2)
        self.assertGreater(len(report['trace']), 0)
        self.assertIn('冷却', report['method'])
        self.assertIn('predicted_focus', report['summary'])
        self.assertIn('dominant_flow_zone', report['summary'])


if __name__ == '__main__':
    unittest.main()
