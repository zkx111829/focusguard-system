from collections import Counter, deque
from dataclasses import dataclass, field
from datetime import datetime
import math
import threading
import time
import uuid

import numpy as np

try:
    from .media_pipe_service import mp_service
    _MP_OK = True
    _MP_ERROR = ''
except Exception as exc:
    mp_service = None
    _MP_OK = False
    _MP_ERROR = str(exc)


STATE_LABELS = {
    'calibrating': '正在校准',
    'focused': '专注',
    'neutral': '一般',
    'distracted': '分心',
    'fatigued': '疲劳',
    'absent': '离开画面',
    'paused': '已暂停',
}


@dataclass
class _TrackingSession:
    tracking_id: str
    started_at: float
    started_wall: datetime
    calibration_started_at: float
    calibration_samples: list = field(default_factory=list)
    calibrated_at: float = None
    baseline: dict = field(default_factory=dict)

    active: bool = True
    ended_at: float = None
    last_frame_at: float = None
    last_sample_at: float = None
    last_result: dict = None

    total_frames: int = 0
    face_detected_count: int = 0
    no_face_count: int = 0
    blink_count: int = 0
    last_eyes_closed: bool = False
    last_blink_at: float = 0.0

    focus_integral: float = 0.0
    focus_duration: float = 0.0
    quality_integral: float = 0.0
    state_seconds: Counter = field(default_factory=Counter)
    report_samples: list = field(default_factory=list)
    score_history: deque = field(default_factory=lambda: deque(maxlen=7))
    openness_history: deque = field(default_factory=lambda: deque(maxlen=5))
    gaze_history: deque = field(default_factory=lambda: deque(maxlen=7))
    head_history: deque = field(default_factory=lambda: deque(maxlen=7))
    quality_history: deque = field(default_factory=lambda: deque(maxlen=7))

    current_state: str = 'calibrating'
    pending_state: str = None
    pending_since: float = None
    eyes_closed_since: float = None
    away_since: float = None


class EyeTrackingService:
    _instance = None
    _instance_lock = threading.Lock()
    _session_ttl_seconds = 60 * 60

    def __new__(cls):
        if cls._instance is None:
            with cls._instance_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if hasattr(self, '_initialized'):
            return
        self._initialized = True
        self._sessions = {}
        self._lock = threading.RLock()

    def start(self):
        now = time.monotonic()
        with self._lock:
            self._cleanup_sessions(now)
            tracking_id = uuid.uuid4().hex
            self._sessions[tracking_id] = _TrackingSession(
                tracking_id=tracking_id,
                started_at=now,
                started_wall=datetime.now(),
                calibration_started_at=now,
            )
            return tracking_id

    def reset(self, tracking_id=None):
        with self._lock:
            if tracking_id:
                self._sessions.pop(tracking_id, None)
            else:
                self._sessions.clear()

    def stop(self, tracking_id):
        with self._lock:
            session = self._get_session(tracking_id)
            if not session:
                return {'success': False, 'message': '追踪会话不存在或已过期'}
            if session.active:
                session.ended_at = time.monotonic()
                session.active = False
                session.current_state = 'paused'
            return {
                'success': True,
                'tracking_id': tracking_id,
                'duration': self._effective_duration(session),
            }

    def process_frame(self, image_base64, tracking_id):
        now = time.monotonic()
        with self._lock:
            session = self._get_session(tracking_id)
            if not session:
                return {'success': False, 'message': '追踪会话不存在或已过期，请重新开始评估'}
            if not session.active:
                return {'success': False, 'message': '当前评估已结束，请重新开始'}
            if not _MP_OK:
                return {
                    'success': False,
                    'message': f'MediaPipe 初始化失败：{_MP_ERROR}',
                }

            face_data = mp_service.process(image_base64)
            session.total_frames += 1
            previous_frame_at = session.last_frame_at
            session.last_frame_at = now

            if not face_data:
                session.no_face_count += 1
                session.current_state = 'absent'
                session.pending_state = None
                session.eyes_closed_since = None
                session.away_since = None
                self._account_elapsed(session, previous_frame_at, now, 'absent', 0)
                result = self._no_face_result(session)
                session.last_result = result
                return result

            session.face_detected_count += 1
            metrics = self._calculate_metrics(session, face_data)

            if not metrics['valid']:
                session.current_state = 'absent'
                session.pending_state = None
                session.eyes_closed_since = None
                session.away_since = None
                self._account_elapsed(session, previous_frame_at, now, 'absent', 0)
                result = self._no_face_result(
                    session,
                    reason='画面中人脸过小或关键点不稳定，请靠近摄像头并保持光线充足',
                )
                session.last_result = result
                return result

            if not session.calibrated_at:
                self._collect_calibration(session, now, face_data)
                if not session.calibrated_at:
                    result = self._calibrating_result(session, face_data, metrics)
                    session.last_result = result
                    return result

            result = self._tracking_result(session, previous_frame_at, now, face_data, metrics)
            session.last_result = result
            return result

    def generate_report(self, tracking_id):
        now = time.monotonic()
        with self._lock:
            session = self._get_session(tracking_id)
            if not session:
                return {'success': False, 'message': '追踪会话不存在或已过期，请重新开始评估'}
            if not session.calibrated_at:
                return {'success': False, 'message': '尚未完成个人基线校准，请保持面部完整并正对摄像头'}

            end_at = session.ended_at or session.last_frame_at or now
            analysis_started = session.calibrated_at
            tracking_duration = max(0.0, end_at - session.started_at)
            observed_duration = sum(session.state_seconds.values())

            if observed_duration < 5 or session.focus_duration < 3 or len(session.report_samples) < 5:
                return {
                    'success': False,
                    'message': '有效追踪数据不足，请至少保持面部可见并持续5秒以上',
                    'summary': {
                        'duration': round(observed_duration, 1),
                        'focus_duration': round(session.focus_duration, 1),
                        'data_points': len(session.report_samples),
                    },
                }

            scores = [sample['focus'] for sample in session.report_samples]
            confidences = [
                sample.get('confidence', sample.get('quality', 0))
                for sample in session.report_samples
            ]
            avg_focus = session.focus_integral / max(0.001, session.focus_duration)
            avg_quality = session.quality_integral / max(0.001, session.focus_duration)
            avg_confidence = float(np.mean(confidences)) if confidences else avg_quality
            focused_ratio = session.state_seconds['focused'] / max(0.001, observed_duration)
            distracted_ratio = session.state_seconds['distracted'] / max(0.001, observed_duration)
            fatigued_ratio = session.state_seconds['fatigued'] / max(0.001, observed_duration)
            absent_ratio = session.state_seconds['absent'] / max(0.001, observed_duration)
            face_coverage = session.focus_duration / max(0.001, observed_duration)

            # The result is based on measured attention time, rather than a
            # handful of favourable frames or the number of requests made.
            overall_score = int(round(
                avg_focus * 0.72
                + focused_ratio * 100 * 0.23
                + avg_quality * 0.05
            ))
            overall_score = max(0, min(100, overall_score))

            if overall_score >= 80:
                level, level_desc, emoji = '优秀', '专注状态整体稳定，能够持续关注当前任务。', '🌟'
            elif overall_score >= 65:
                level, level_desc, emoji = '良好', '多数时间保持专注，仍有少量分心或疲劳时段。', '👍'
            elif overall_score >= 50:
                level, level_desc, emoji = '一般', '能够完成基本任务，但专注时长和稳定性仍需加强。', '📌'
            else:
                level, level_desc, emoji = '需要提升', '分心、疲劳或离开画面的时间较多，建议先休息再训练。', '💪'

            if focused_ratio >= 0.7:
                state_summary = '大部分有效时间内视线朝向前方，头部姿态较稳定。'
            elif fatigued_ratio >= 0.2:
                state_summary = '检测到较长时间的闭眼或眼睑下垂，当前更接近疲劳状态。'
            elif distracted_ratio >= 0.2:
                state_summary = '检测到较长时间的视线或头部偏离，主要表现为分心状态。'
            elif absent_ratio >= 0.2:
                state_summary = '面部离开画面的时间较多，报告可信度受到影响。'
            else:
                state_summary = '专注状态接近临界值，可能处于轻度波动状态。'
            level_desc = f'{level_desc} {state_summary}'

            stability = self._stability_label(scores)
            stability_score = int(round(max(0.0, 100.0 - float(np.std(scores)) * 2.2)))
            trend_value, trend_desc = self._trend(session)

            suggestions = []
            if focused_ratio < 0.6:
                suggestions.append('先进行5分钟低难度训练，等专注状态稳定后再延长时长。')
            if distracted_ratio >= 0.2:
                suggestions.append('训练前关闭无关通知，并把视线目标保持在屏幕中央区域。')
            if fatigued_ratio >= 0.15:
                suggestions.append('检测到持续疲劳信号，建议休息5-10分钟、远眺并补充水分。')
            if face_coverage < 0.85 or absent_ratio >= 0.15:
                suggestions.append('请固定摄像头并保持面部完整入镜，避免报告把“无数据”误判为学习状态。')
            if avg_quality < 65:
                suggestions.append('当前画面质量偏低，请增加正面光线并避免逆光或过小的面部画面。')
            if trend_value <= -5:
                suggestions.append('后半段专注度下降明显，建议缩短单次训练时长。')
            if not suggestions:
                suggestions.append('保持当前节奏；下一轮可小幅增加任务难度，但不要一次增加过多。')

            state_distribution = {}
            for state in ('focused', 'neutral', 'distracted', 'fatigued', 'absent'):
                seconds = float(session.state_seconds.get(state, 0.0))
                state_distribution[state] = {
                    'label': STATE_LABELS[state],
                    'seconds': round(seconds, 1),
                    'percent': round(seconds / max(0.001, observed_duration) * 100, 1),
                }

            warnings = []
            if face_coverage < 0.8:
                warnings.append('有效画面覆盖率偏低，综合结果已因此降权。')
            if avg_quality < 60:
                warnings.append('摄像头采样质量偏低，建议改善光线和拍摄距离。')

            robust_low = int(round(float(np.percentile(scores, 10))))
            robust_high = int(round(float(np.percentile(scores, 90))))

            return {
                'success': True,
                'summary': {
                    'duration': int(round(observed_duration)),
                    'tracking_duration': int(round(tracking_duration)),
                    'focus_duration': round(session.focus_duration, 1),
                    'avg_focus': int(round(avg_focus)),
                    'overall_score': overall_score,
                    'max_focus': robust_high,
                    'min_focus': robust_low,
                    'stability': stability,
                    'stability_score': stability_score,
                    'data_points': len(scores),
                    'face_detected_count': session.face_detected_count,
                    'no_face_count': session.no_face_count,
                    'face_coverage': round(face_coverage * 100, 1),
                    'signal_quality': int(round(avg_quality)),
                    'avg_confidence': int(round(avg_confidence)),
                    'calibration_samples': len(session.calibration_samples),
                    'blink_count': session.blink_count,
                    'state_distribution': state_distribution,
                },
                'evaluation': {
                    'level': level,
                    'description': level_desc,
                    'emoji': emoji,
                    'trend': trend_desc,
                    'trend_value': round(trend_value, 1),
                    'basis': (
                        '综合评分由有效专注度（72%）、专注时长占比（23%）和画面质量（5%）组成；'
                        '专注度融合虹膜、表情 blendshape、头部姿态及多帧稳定性。'
                    ),
                },
                'suggestions': suggestions,
                'warnings': warnings,
                'limitations': (
                    '本结果基于摄像头可见的眼睑、虹膜、表情 blendshape 与头部姿态，'
                    '并使用个人基线校准和多帧平滑；仍是专注状态辅助评估，不能替代医学诊断。'
                ),
                'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            }

    def _get_session(self, tracking_id):
        session = self._sessions.get(tracking_id)
        if not session:
            return None
        return session

    def _cleanup_sessions(self, now):
        expired = [
            tracking_id
            for tracking_id, session in self._sessions.items()
            if not session.active and now - session.started_at > self._session_ttl_seconds
        ]
        for tracking_id in expired:
            self._sessions.pop(tracking_id, None)
        if len(self._sessions) > 64:
            oldest = sorted(self._sessions.items(), key=lambda item: item[1].started_at)
            for tracking_id, _ in oldest[:len(self._sessions) - 64]:
                self._sessions.pop(tracking_id, None)

    def _collect_calibration(self, session, now, face_data):
        ear = float(face_data.get('avg_ear', 0))
        face_area = float(face_data.get('face_area_ratio', 0))
        quality = float(face_data.get('frame_quality', 100))
        blink_blend = float(face_data.get('blink_blend', 0))
        if (
            0.04 <= ear <= 0.65
            and face_area >= 0.025
            and quality >= 35
            and blink_blend < 0.5
        ):
            session.calibration_samples.append({
                'ear': ear,
                'gaze_horizontal': float(face_data.get('gaze_horizontal', 0)),
                'gaze_vertical': float(face_data.get('gaze_vertical', 0)),
                'gaze_blend_horizontal': float(face_data.get('gaze_blend_horizontal', 0)),
                'gaze_blend_vertical': float(face_data.get('gaze_blend_vertical', 0)),
                'roll': float(face_data.get('roll', 0)),
                'yaw': float(face_data.get('yaw', 0)),
                'pitch': float(face_data.get('pitch', 0)),
                'gaze_available': bool(face_data.get('gaze_available', False)),
                'gaze_blend_available': bool(face_data.get('gaze_blend_available', False)),
                'quality': quality,
            })

        elapsed = now - session.calibration_started_at
        if elapsed >= 2.0 and len(session.calibration_samples) >= 12:
            keys = (
                'ear',
                'gaze_horizontal',
                'gaze_vertical',
                'gaze_blend_horizontal',
                'gaze_blend_vertical',
                'roll',
                'yaw',
                'pitch',
            )
            session.baseline = {
                key: float(np.median([sample[key] for sample in session.calibration_samples]))
                for key in keys
            }
            sample_count = len(session.calibration_samples)
            session.baseline['gaze_available'] = (
                sum(sample['gaze_available'] for sample in session.calibration_samples)
                / sample_count >= 0.8
            )
            session.baseline['gaze_blend_available'] = (
                sum(sample['gaze_blend_available'] for sample in session.calibration_samples)
                / sample_count >= 0.8
            )
            session.baseline['gaze_h_threshold'] = self._adaptive_threshold(
                session.calibration_samples, 'gaze_horizontal', 0.06, 0.14
            )
            session.baseline['gaze_v_threshold'] = self._adaptive_threshold(
                session.calibration_samples, 'gaze_vertical', 0.07, 0.16
            )
            session.baseline['gaze_blend_h_threshold'] = self._adaptive_threshold(
                session.calibration_samples, 'gaze_blend_horizontal', 0.045, 0.12
            )
            session.baseline['gaze_blend_v_threshold'] = self._adaptive_threshold(
                session.calibration_samples, 'gaze_blend_vertical', 0.05, 0.14
            )
            session.baseline['yaw_threshold'] = self._adaptive_threshold(
                session.calibration_samples, 'yaw', 7.0, 14.0
            )
            session.baseline['pitch_threshold'] = self._adaptive_threshold(
                session.calibration_samples, 'pitch', 7.0, 14.0
            )
            session.baseline['roll_threshold'] = self._adaptive_threshold(
                session.calibration_samples, 'roll', 8.0, 17.0
            )
            session.calibrated_at = now
            session.last_sample_at = now
            session.current_state = 'calibrating'

    def _calibrating_result(self, session, face_data, metrics):
        elapsed = max(0.0, time.monotonic() - session.calibration_started_at)
        progress = min(99, int((len(session.calibration_samples) / 12) * 65 + (elapsed / 2.0) * 34))
        return {
            'success': True,
            'face_detected': True,
            'eye_openness': metrics['eye_openness'],
            'focus_score': 0,
            'avg_focus': 0,
            'duration': int(elapsed),
            'attention_state': 'calibrating',
            'state_label': STATE_LABELS['calibrating'],
            'state_reason': '请自然平视屏幕并保持面部完整入镜',
            'tracking_status': 'calibrating',
            'calibration_progress': progress,
            'signal_quality': metrics['signal_quality'],
            'confidence': metrics.get('confidence', metrics['signal_quality']),
            'stability': '校准中',
            'valid': True,
            'blink_count': session.blink_count,
            'source': 'mediapipe',
            **self._raw_response_fields(face_data),
        }

    def _tracking_result(self, session, previous_frame_at, now, face_data, metrics):
        state, reason = self._select_state(session, now, metrics)
        session.current_state = state

        focus = int(round(metrics['focus']))
        session.score_history.append(focus)
        smooth_focus = int(round(float(np.median(session.score_history)))) if session.score_history else focus
        session.openness_history.append(metrics['eye_openness'])
        smooth_openness = int(round(float(np.median(session.openness_history))))

        self._account_elapsed(session, previous_frame_at, now, state, smooth_focus, metrics['signal_quality'])

        if session.last_sample_at is None or now - session.last_sample_at >= 0.5:
            session.report_samples.append({
                't': round(now - session.calibrated_at, 3),
                'focus': smooth_focus,
                'state': state,
                'quality': metrics['signal_quality'],
                'confidence': metrics['confidence'],
            })
            session.last_sample_at = now

        avg_focus = (
            session.focus_integral / session.focus_duration
            if session.focus_duration > 0.01 else smooth_focus
        )
        elapsed = max(0.0, now - session.calibrated_at)
        return {
            'success': True,
            'face_detected': True,
            'eye_openness': smooth_openness,
            'focus_score': smooth_focus,
            'avg_focus': int(round(avg_focus)),
            'duration': int(elapsed),
            'attention_state': state,
            'state_label': STATE_LABELS[state],
            'state_reason': reason,
            'tracking_status': 'tracking',
            'signal_quality': metrics['signal_quality'],
            'confidence': metrics['confidence'],
            'stability': metrics['stability_score'],
            'gaze_score': int(round(metrics['gaze_score'])),
            'head_score': int(round(metrics['head_score'])),
            'gaze_signal_available': metrics['gaze_signal_available'],
            'valid': True,
            'blink_count': session.blink_count,
            'gaze_label': metrics['gaze_label'],
            'pose_label': metrics['pose_label'],
            'calibrated': True,
            'source': 'mediapipe',
            **self._raw_response_fields(face_data),
        }

    @staticmethod
    def _adaptive_threshold(samples, key, minimum, maximum):
        values = [float(sample[key]) for sample in samples]
        if len(values) < 4:
            return float(minimum)
        median = float(np.median(values))
        mad = float(np.median(np.abs(np.asarray(values) - median)))
        return float(np.clip(max(minimum, mad * 1.4826 * 4.0), minimum, maximum))

    @staticmethod
    def _signal_score(normalized_deviation):
        value = max(0.0, float(normalized_deviation))
        if value <= 0.75:
            return 100.0
        if value <= 1.25:
            return 100.0 - (value - 0.75) / 0.50 * 30.0
        return max(0.0, 70.0 - (value - 1.25) * 30.0)

    @staticmethod
    def _smooth_history(history):
        return float(np.median(history)) if history else 0.0

    def _calculate_metrics(self, session, face_data):
        ear = float(face_data.get('avg_ear', 0))
        face_area = float(face_data.get('face_area_ratio', 0))
        valid = ear > 0.04 and face_area >= 0.025
        if not valid:
            return {'valid': False, 'eye_openness': 0, 'signal_quality': 0}

        baseline = session.baseline or {}
        baseline_ear = max(0.08, float(baseline.get('ear', 0.28)))
        ear_ratio = ear / baseline_ear
        eye_openness = int(round(max(0.0, min(1.0, ear_ratio)) * 100))

        gaze_h = float(face_data.get('gaze_horizontal', 0))
        gaze_v = float(face_data.get('gaze_vertical', 0))
        gaze_blend_h = float(face_data.get('gaze_blend_horizontal', 0))
        gaze_blend_v = float(face_data.get('gaze_blend_vertical', 0))
        gaze_available = bool(face_data.get('gaze_available', False))
        gaze_blend_available = bool(face_data.get('gaze_blend_available', False))

        iris_gaze_ready = gaze_available and baseline.get('gaze_available', True)
        blend_gaze_ready = (
            gaze_blend_available and baseline.get('gaze_blend_available', False)
        )
        if iris_gaze_ready or blend_gaze_ready:
            h_components = []
            v_components = []
            if iris_gaze_ready:
                h_components.append(
                    (gaze_h - float(baseline.get('gaze_horizontal', 0)))
                    / max(0.01, float(baseline.get('gaze_h_threshold', 0.06)))
                )
                v_components.append(
                    (gaze_v - float(baseline.get('gaze_vertical', 0)))
                    / max(0.01, float(baseline.get('gaze_v_threshold', 0.07)))
                )
            if blend_gaze_ready:
                h_components.append(
                    (gaze_blend_h - float(baseline.get('gaze_blend_horizontal', 0)))
                    / max(0.01, float(baseline.get('gaze_blend_h_threshold', 0.045)))
                )
                v_components.append(
                    (gaze_blend_v - float(baseline.get('gaze_blend_vertical', 0)))
                    / max(0.01, float(baseline.get('gaze_blend_v_threshold', 0.05)))
                )
            gaze_h_ratio = float(np.mean(h_components))
            gaze_v_ratio = float(np.mean(v_components))
            gaze_extent = max(abs(gaze_h_ratio), abs(gaze_v_ratio))
            gaze_score = self._signal_score(gaze_extent)
            gaze_signal_available = True
        else:
            gaze_h_ratio = 0.0
            gaze_v_ratio = 0.0
            gaze_extent = 1.1
            gaze_score = 55.0
            gaze_signal_available = False

        yaw = float(face_data.get('yaw', 0))
        pitch = float(face_data.get('pitch', 0))
        roll = float(face_data.get('roll', 0))
        yaw_ratio = (
            yaw - float(baseline.get('yaw', 0))
        ) / max(1.0, float(baseline.get('yaw_threshold', 7.0)))
        pitch_ratio = (
            pitch - float(baseline.get('pitch', 0))
        ) / max(1.0, float(baseline.get('pitch_threshold', 7.0)))
        roll_ratio = (
            roll - float(baseline.get('roll', 0))
        ) / max(1.0, float(baseline.get('roll_threshold', 8.0)))
        head_extent = max(abs(yaw_ratio), abs(pitch_ratio), abs(roll_ratio))
        head_score = self._signal_score(head_extent)

        if ear_ratio >= 0.9:
            eye_score = 100.0
        elif ear_ratio >= 0.65:
            eye_score = 60.0 + (ear_ratio - 0.65) / 0.25 * 40.0
        elif ear_ratio >= 0.35:
            eye_score = (ear_ratio - 0.35) / 0.30 * 60.0
        else:
            eye_score = max(0.0, ear_ratio / 0.35 * 35.0)

        blink_strength = float(face_data.get('blink_blend', 0))
        blink_blend_closed = (
            bool(face_data.get('blink_available', False)) and blink_strength >= 0.55
        )
        eyes_closed = ear_ratio < 0.55 or blink_blend_closed
        now = time.monotonic()
        if (
            eyes_closed
            and not session.last_eyes_closed
            and now - session.last_blink_at >= 0.18
        ):
            session.blink_count += 1
            session.last_blink_at = now
        session.last_eyes_closed = eyes_closed

        session.gaze_history.append(gaze_extent)
        session.head_history.append(head_extent)
        smooth_gaze_extent = self._smooth_history(session.gaze_history)
        smooth_head_extent = self._smooth_history(session.head_history)
        smooth_gaze_score = self._signal_score(smooth_gaze_extent)
        smooth_head_score = self._signal_score(smooth_head_extent)

        raw_quality = face_data.get('frame_quality')
        if raw_quality is None:
            signal_quality = min(100.0, 55.0 + face_area * 300.0)
        else:
            signal_quality = float(raw_quality)
        if not gaze_signal_available:
            signal_quality = max(30.0, signal_quality - 18.0)
        session.quality_history.append(signal_quality)
        smooth_quality = self._smooth_history(session.quality_history)
        confidence = int(round(np.clip(
            smooth_quality * (0.96 if gaze_signal_available else 0.78),
            0,
            100,
        )))

        focus = max(0.0, min(100.0,
            smooth_gaze_score * 0.46
            + smooth_head_score * 0.28
            + eye_score * 0.18
            + confidence * 0.08
        ))

        gaze_away = smooth_gaze_extent > 1.25
        head_away = smooth_head_extent > 1.25
        if abs(gaze_h_ratio) > 0.85:
            gaze_label = '向右偏离' if gaze_h_ratio > 0 else '向左偏离'
        elif abs(gaze_v_ratio) > 0.9:
            gaze_label = '向下偏离' if gaze_v_ratio > 0 else '向上偏离'
        else:
            gaze_label = '注视前方'

        pose_parts = []
        if abs(yaw_ratio) > 0.9:
            pose_parts.append('头部偏转')
        if abs(pitch_ratio) > 0.9:
            pose_parts.append('头部俯仰')
        if abs(roll_ratio) > 0.9:
            pose_parts.append('头部倾斜')
        pose_label = '·'.join(pose_parts) if pose_parts else '姿态端正'

        history = list(session.score_history)
        stability_score = (
            int(round(max(0.0, 100.0 - float(np.std(history)) * 2.2)))
            if len(history) >= 3 else 100
        )

        return {
            'valid': True,
            'ear_ratio': ear_ratio,
            'eye_openness': eye_openness,
            'gaze_score': smooth_gaze_score,
            'head_score': smooth_head_score,
            'eye_score': eye_score,
            'focus': focus,
            'eyes_closed': eyes_closed,
            'gaze_away': gaze_away,
            'head_away': head_away,
            'gaze_extent': smooth_gaze_extent,
            'head_extent': smooth_head_extent,
            'signal_quality': int(round(smooth_quality)),
            'confidence': confidence,
            'stability_score': stability_score,
            'gaze_signal_available': gaze_signal_available,
            'gaze_label': gaze_label,
            'pose_label': pose_label,
        }

    def _select_state(self, session, now, metrics):
        if metrics['eyes_closed']:
            if session.eyes_closed_since is None:
                session.eyes_closed_since = now
        else:
            session.eyes_closed_since = None

        away = metrics['gaze_away'] or metrics['head_away']
        if away:
            if session.away_since is None:
                session.away_since = now
        else:
            session.away_since = None

        if session.eyes_closed_since is not None and now - session.eyes_closed_since >= 1.0:
            target = 'fatigued'
            reason = '持续闭眼或眼睑明显下垂'
        elif away and session.away_since is not None and now - session.away_since >= 0.8:
            target = 'distracted'
            reason = '视线或头部持续偏离屏幕'
        elif metrics['confidence'] < 40:
            target = 'neutral'
            reason = '画面质量或关键点置信度偏低，暂不作出高强度判断'
        elif metrics['focus'] >= 64:
            target = 'focused'
            reason = '视线朝向前方，头部姿态稳定'
        elif metrics['focus'] >= 47:
            target = 'neutral'
            reason = '状态处于专注与分心之间'
        else:
            target = 'distracted'
            reason = '专注相关信号持续偏低'

        dwell = {
            'focused': 0.4,
            'neutral': 0.7,
            'distracted': 0.6,
            'fatigued': 0.3,
        }
        if target != session.pending_state:
            session.pending_state = target
            session.pending_since = now
        if target == session.current_state:
            session.pending_state = target
            session.pending_since = None
            if target == 'focused':
                reason = '视线朝向前方，头部姿态稳定'
            return target, reason
        if session.current_state in ('calibrating', 'absent'):
            session.current_state = target
            session.pending_state = target
            session.pending_since = None
            return target, reason
        if session.pending_since is not None and now - session.pending_since >= dwell.get(target, 0.7):
            session.current_state = target
        return session.current_state, reason

    def _account_elapsed(self, session, previous_frame_at, now, state, focus=0, quality=0):
        if previous_frame_at is None or not session.calibrated_at:
            return
        dt = max(0.0, min(0.5, now - previous_frame_at))
        if dt <= 0:
            return
        session.state_seconds[state] += dt
        if state != 'absent':
            session.focus_duration += dt
            session.focus_integral += focus * dt
            session.quality_integral += quality * dt

    def _no_face_result(self, session, reason='未检测到人脸，当前无法判断专注状态'):
        avg_focus = (
            session.focus_integral / session.focus_duration
            if session.focus_duration > 0.01 else 0
        )
        now = time.monotonic()
        elapsed = now - session.calibrated_at if session.calibrated_at else now - session.started_at
        return {
            'success': True,
            'face_detected': False,
            'eye_openness': 0,
            'focus_score': 0,
            'avg_focus': int(round(avg_focus)),
            'duration': int(max(0, elapsed)),
            'attention_state': 'absent',
            'state_label': STATE_LABELS['absent'],
            'state_reason': reason,
            'tracking_status': 'no_face',
            'signal_quality': 0,
            'confidence': 0,
            'stability': '无数据',
            'valid': False,
            'blink_count': session.blink_count,
            'source': 'mediapipe',
        }

    def _raw_response_fields(self, face_data):
        return {
            'raw_focus': face_data.get('raw_focus', 0),
            'avg_ear': face_data.get('avg_ear', 0),
            'left_ear': face_data.get('left_ear', 0),
            'right_ear': face_data.get('right_ear', 0),
            'gaze_horizontal': face_data.get('gaze_horizontal', 0),
            'gaze_vertical': face_data.get('gaze_vertical', 0),
            'gaze_available': face_data.get('gaze_available', False),
            'gaze_blend_horizontal': face_data.get('gaze_blend_horizontal', 0),
            'gaze_blend_vertical': face_data.get('gaze_blend_vertical', 0),
            'gaze_blend_available': face_data.get('gaze_blend_available', False),
            'blink_blend': face_data.get('blink_blend', 0),
            'blink_available': face_data.get('blink_available', False),
            'mouth_openness': face_data.get('mouth_openness', 0),
            'roll': face_data.get('roll', 0),
            'yaw': face_data.get('yaw', 0),
            'pitch': face_data.get('pitch', 0),
            'face_rect': face_data.get('face_rect'),
            'face_area_ratio': face_data.get('face_area_ratio', 0),
            'brightness': face_data.get('brightness', 0),
            'sharpness': face_data.get('sharpness', 0),
            'frame_quality': face_data.get('frame_quality', 0),
            'tracking_mode': face_data.get('tracking_mode', 'unknown'),
            'annotated': face_data.get('annotated'),
        }

    def _effective_duration(self, session):
        end_at = session.ended_at or session.last_frame_at or time.monotonic()
        return int(round(sum(session.state_seconds.values()) if session.calibrated_at else end_at - session.started_at))

    def _stability_label(self, scores):
        if len(scores) < 2:
            return '样本不足'
        std_dev = float(np.std(scores))
        if std_dev < 10:
            return '非常稳定'
        if std_dev < 18:
            return '比较稳定'
        return '波动较大'

    def _trend(self, session):
        samples = session.report_samples
        if len(samples) < 4:
            return 0.0, '数据较少，暂不判断趋势'

        end_t = samples[-1]['t']
        recent = [s['focus'] for s in samples if s['t'] >= max(0, end_t - 15)]
        previous = [s['focus'] for s in samples if end_t - 30 <= s['t'] < end_t - 15]
        if len(recent) < 3 or len(previous) < 3:
            midpoint = len(samples) // 2
            previous = [s['focus'] for s in samples[:midpoint]]
            recent = [s['focus'] for s in samples[midpoint:]]

        if not previous or not recent:
            return 0.0, '数据较少，暂不判断趋势'
        delta = float(np.mean(recent) - np.mean(previous))
        if delta > 5:
            return delta, '后半段专注度明显上升，状态正在恢复。'
        if delta > 2:
            return delta, '后半段专注度略有上升。'
        if delta < -5:
            return delta, '后半段专注度明显下降，可能正在疲劳或分心。'
        if delta < -2:
            return delta, '后半段专注度略有下降。'
        return delta, '专注度整体保持稳定。'
