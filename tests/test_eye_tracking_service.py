import unittest

import services.eye_tracking_service as eye_module
from services.eye_tracking_service import EyeTrackingService


class FakeClock:
    def __init__(self, start=100.0):
        self.value = start

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


class FakeMediaPipe:
    def __init__(self):
        self.face = self.normal_face()

    @staticmethod
    def normal_face():
        return {
            'face_detected': True,
            'focus_score': 100,
            'raw_focus': 100,
            'eye_openness': 94,
            'avg_ear': 0.30,
            'left_ear': 0.30,
            'right_ear': 0.30,
            'gaze_horizontal': 0.02,
            'gaze_vertical': 0.01,
            'gaze_available': True,
            'gaze_blend_horizontal': 0.01,
            'gaze_blend_vertical': 0.0,
            'gaze_blend_available': True,
            'blink_blend': 0.04,
            'blink_available': True,
            'mouth_openness': 0.1,
            'roll': 1.0,
            'yaw': 2.0,
            'pitch': -1.0,
            'face_rect': {'x': 100, 'y': 80, 'w': 240, 'h': 300},
            'face_area_ratio': 0.18,
            'frame_quality': 92,
            'annotated': None,
        }

    def process(self, _image, include_annotation=False):
        return dict(self.face) if self.face else None


class EyeTrackingServiceTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.mediapipe = FakeMediaPipe()
        self.original_mp = eye_module.mp_service
        self.original_mp_ok = eye_module._MP_OK
        self.original_monotonic = eye_module.time.monotonic
        eye_module.mp_service = self.mediapipe
        eye_module._MP_OK = True
        eye_module.time.monotonic = self.clock
        self.service = EyeTrackingService()
        self.service.reset()
        self.tracking_id = self.service.start()

    def tearDown(self):
        self.service.reset()
        eye_module.mp_service = self.original_mp
        eye_module._MP_OK = self.original_mp_ok
        eye_module.time.monotonic = self.original_monotonic

    def feed(self, count, face=None):
        result = None
        if face is not None:
            self.mediapipe.face = face
        for _ in range(count):
            result = self.service.process_frame('frame', self.tracking_id)
            self.clock.advance(0.1)
        return result

    def calibrate(self):
        self.feed(25)
        self.assertTrue(self.service._sessions[self.tracking_id].calibrated_at)

    def test_calibration_creates_personal_baseline_and_focused_report(self):
        self.calibrate()
        result = self.feed(80)
        self.assertTrue(result['face_detected'])
        self.assertEqual(result['attention_state'], 'focused')
        self.assertGreaterEqual(result['focus_score'], 80)
        self.assertGreaterEqual(result['confidence'], 80)
        self.assertGreaterEqual(result['stability'], 80)
        self.assertTrue(result['gaze_signal_available'])

        report = self.service.generate_report(self.tracking_id)
        self.assertTrue(report['success'])
        self.assertGreaterEqual(report['summary']['avg_focus'], 80)
        self.assertGreaterEqual(report['summary']['avg_confidence'], 80)
        self.assertGreater(report['summary']['state_distribution']['focused']['percent'], 80)

    def test_sustained_gaze_deviation_is_reported_as_distraction(self):
        self.calibrate()
        self.feed(30)

        away = FakeMediaPipe.normal_face()
        away['gaze_horizontal'] = 0.45
        result = self.feed(30, away)
        self.assertEqual(result['attention_state'], 'distracted')

        report = self.service.generate_report(self.tracking_id)
        self.assertTrue(report['success'])
        self.assertGreater(report['summary']['state_distribution']['distracted']['seconds'], 0)

    def test_sustained_eye_closure_is_reported_as_fatigue(self):
        self.calibrate()
        self.feed(30)

        tired = FakeMediaPipe.normal_face()
        tired['avg_ear'] = 0.10
        result = self.feed(25, tired)
        self.assertEqual(result['attention_state'], 'fatigued')

        report = self.service.generate_report(self.tracking_id)
        self.assertTrue(report['success'])
        self.assertGreater(report['summary']['state_distribution']['fatigued']['seconds'], 0)

    def test_single_frame_gaze_spike_is_suppressed_by_temporal_filter(self):
        self.calibrate()
        self.feed(24)

        spike = FakeMediaPipe.normal_face()
        spike['gaze_horizontal'] = 0.45
        spike['gaze_blend_horizontal'] = 0.22
        result = self.feed(1, spike)

        self.assertEqual(result['attention_state'], 'focused')
        self.assertGreater(result['gaze_score'], 80)

    def test_sustained_head_deviation_is_reported_as_distraction(self):
        self.calibrate()
        self.feed(25)

        turned = FakeMediaPipe.normal_face()
        turned['yaw'] = 35.0
        result = self.feed(20, turned)

        self.assertEqual(result['attention_state'], 'distracted')

    def test_low_quality_frames_lower_confidence_and_avoid_false_focus(self):
        self.calibrate()
        self.feed(25)

        low_quality = FakeMediaPipe.normal_face()
        low_quality['frame_quality'] = 20
        result = self.feed(15, low_quality)

        self.assertLess(result['confidence'], 40)
        self.assertNotEqual(result['attention_state'], 'focused')

    def test_missing_face_is_counted_as_absent_instead_of_high_focus(self):
        self.calibrate()
        focused = self.feed(40)
        self.assertEqual(focused['attention_state'], 'focused')

        self.mediapipe.face = None
        missing = self.feed(25)
        self.assertFalse(missing['face_detected'])
        self.assertEqual(missing['attention_state'], 'absent')

        report = self.service.generate_report(self.tracking_id)
        self.assertTrue(report['success'])
        summary = report['summary']
        self.assertGreater(summary['state_distribution']['absent']['seconds'], 0)
        self.assertLess(summary['overall_score'], summary['avg_focus'])
        self.assertLess(summary['face_coverage'], 100)


if __name__ == '__main__':
    unittest.main()
