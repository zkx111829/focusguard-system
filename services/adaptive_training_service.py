from collections import Counter, deque
from dataclasses import dataclass, field
from datetime import datetime
import math
import threading
import time
import uuid

import numpy as np


DIFFICULTY_LEVELS = {
    1: {
        'name': '稳态',
        'cue_gap_ms': 650,
        'response_window_ms': 1400,
        'no_go_ratio': 0.16,
        'direction_ratio': 0.00,
        'distractors': 0,
    },
    2: {
        'name': '专注',
        'cue_gap_ms': 520,
        'response_window_ms': 1200,
        'no_go_ratio': 0.22,
        'direction_ratio': 0.10,
        'distractors': 1,
    },
    3: {
        'name': '敏捷',
        'cue_gap_ms': 420,
        'response_window_ms': 1000,
        'no_go_ratio': 0.28,
        'direction_ratio': 0.24,
        'distractors': 2,
    },
    4: {
        'name': '挑战',
        'cue_gap_ms': 330,
        'response_window_ms': 850,
        'no_go_ratio': 0.34,
        'direction_ratio': 0.38,
        'distractors': 3,
    },
    5: {
        'name': '极限',
        'cue_gap_ms': 260,
        'response_window_ms': 700,
        'no_go_ratio': 0.40,
        'direction_ratio': 0.50,
        'distractors': 4,
    },
}


@dataclass
class _AdaptiveSession:
    session_id: str
    started_at: float
    started_wall: datetime
    target_duration: int
    level: int = 2
    max_level: int = 2
    active: bool = True
    ended_at: float = None
    last_adjust_at: float = 0.0
    safe_mode_until: float = 0.0
    last_trial_id: str = None
    last_trace_at: float = 0.0
    last_anchor_at: float = 0.0
    early_warning_count: int = 0

    focus_window: deque = field(default_factory=lambda: deque(maxlen=15))
    confidence_window: deque = field(default_factory=lambda: deque(maxlen=15))
    trial_window: deque = field(default_factory=lambda: deque(maxlen=12))
    reaction_window: deque = field(default_factory=lambda: deque(maxlen=12))
    focus_trace: list = field(default_factory=list)
    events: list = field(default_factory=list)
    level_seconds: Counter = field(default_factory=Counter)
    last_update_at: float = None
    last_focus: int = 0
    last_attention_state: str = 'calibrating'
    last_forecast: dict = field(default_factory=dict)
    last_flow: dict = field(default_factory=dict)


class AdaptiveTrainingService:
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

    def start(self, target_duration=60):
        now = time.monotonic()
        duration = max(30, min(300, int(target_duration or 60)))
        with self._lock:
            self._cleanup(now)
            session_id = uuid.uuid4().hex
            session = _AdaptiveSession(
                session_id=session_id,
                started_at=now,
                started_wall=datetime.now(),
                target_duration=duration,
            )
            self._sessions[session_id] = session
            session.events.append(self._event(now, 'session_started', '自适应会话已建立', 2))
            return {
                'success': True,
                'session_id': session_id,
                'difficulty': session.level,
                'level_name': DIFFICULTY_LEVELS[session.level]['name'],
                'parameters': dict(DIFFICULTY_LEVELS[session.level]),
                'target_duration': duration,
            }

    def reset(self, session_id=None):
        with self._lock:
            if session_id:
                self._sessions.pop(session_id, None)
            else:
                self._sessions.clear()

    def observe(self, session_id, payload):
        now = time.monotonic()
        with self._lock:
            session = self._sessions.get(session_id)
            if not session:
                return {'success': False, 'message': '自适应训练会话不存在或已过期'}
            if not session.active:
                return {'success': False, 'message': '当前自适应训练已经结束'}

            self._account_elapsed(session, now)
            session.last_update_at = now

            state = str(payload.get('attention_state') or 'neutral')
            face_detected = bool(payload.get('face_detected', state not in ('absent', 'calibrating')))
            focus = self._clip(payload.get('focus_score', 0), 0, 100)
            confidence = self._clip(
                payload.get('confidence', payload.get('signal_quality', 0)),
                0,
                100,
            )
            session.last_attention_state = state
            if face_detected and state not in ('calibrating', 'absent'):
                session.focus_window.append(focus)
                session.confidence_window.append(confidence)
                session.last_focus = int(round(focus))

            self._record_performance(session, payload.get('performance') or {})
            metrics = self._metrics(session)
            forecast = self._forecast_focus(session)
            flow = self._flow_insight(session, metrics)
            session.last_forecast = forecast
            session.last_flow = flow
            if now - session.last_trace_at >= 1.0:
                session.focus_trace.append({
                    't': round(now - session.started_at, 1),
                    'focus': session.last_focus,
                    'confidence': int(round(confidence)),
                    'state': state,
                    'difficulty': session.level,
                    'forecast': forecast['predicted_focus'],
                    'risk': forecast['risk_score'],
                    'flow_zone': flow['zone'],
                    'skill': flow['skill'],
                    'challenge': flow['challenge'],
                })
                session.last_trace_at = now

            action, reason, adjusted = self._decide(session, now, state, metrics, forecast)
            return {
                'success': True,
                'session_id': session_id,
                'difficulty': session.level,
                'level_name': DIFFICULTY_LEVELS[session.level]['name'],
                'parameters': dict(DIFFICULTY_LEVELS[session.level]),
                'metrics': metrics,
                'action': action,
                'reason': reason,
                'adjusted': adjusted,
                'forecast': forecast,
                'flow': flow,
                'elapsed': int(max(0, now - session.started_at)),
                'remaining': int(max(0, session.target_duration - (now - session.started_at))),
            }

    def stop(self, session_id):
        now = time.monotonic()
        with self._lock:
            session = self._sessions.get(session_id)
            if not session:
                return {'success': False, 'message': '自适应训练会话不存在或已过期'}
            if session.active:
                self._account_elapsed(session, now)
                session.active = False
                session.ended_at = now
                session.events.append(self._event(now, 'session_stopped', '自适应会话结束', session.level))

            metrics = self._metrics(session)
            forecast = session.last_forecast or self._forecast_focus(session)
            flow = session.last_flow or self._flow_insight(session, metrics)
            focus_scores = list(session.focus_window)
            stability = (
                max(0.0, 100.0 - float(np.std(focus_scores)) * 2.2)
                if len(focus_scores) >= 3 else 100.0
            )
            overall = int(round(
                metrics['avg_focus'] * 0.50
                + metrics['accuracy'] * 0.35
                + stability * 0.15
            ))
            overall = int(self._clip(overall, 0, 100))
            if overall >= 82:
                level_label = '自适应专注优秀'
                description = '在高难度下仍能保持稳定专注与任务准确性。'
            elif overall >= 68:
                level_label = '自适应专注良好'
                description = '系统能跟随你的状态调节任务，整体表现稳定。'
            elif overall >= 52:
                level_label = '自适应能力形成中'
                description = '已经出现有效恢复，但高负荷下的稳定性仍可提升。'
            else:
                level_label = '建议降低起始负荷'
                description = '分心或疲劳信号较多，下一次应缩短任务并优先恢复状态。'

            peak_risk = max(
                [float(point.get('risk', 0)) for point in session.focus_trace]
                + [float(forecast.get('risk_score', 0))]
            )
            flow_counts = Counter(
                point.get('flow_zone') for point in session.focus_trace
                if point.get('flow_zone')
            )
            dominant_flow = flow_counts.most_common(1)[0][0] if flow_counts else flow['zone']

            return {
                'success': True,
                'summary': {
                    'overall_score': overall,
                    'avg_focus': metrics['avg_focus'],
                    'accuracy': metrics['accuracy'],
                    'avg_reaction_ms': metrics['avg_reaction_ms'],
                    'avg_confidence': metrics['avg_confidence'],
                    'stability_score': int(round(stability)),
                    'initial_level': 2,
                    'final_level': session.level,
                    'max_level': session.max_level,
                    'trial_count': metrics['trial_count'],
                    'duration': int(round(max(0, (session.ended_at or now) - session.started_at))),
                    'predicted_focus': forecast['predicted_focus'],
                    'peak_decline_risk': int(round(peak_risk)),
                    'early_warning_count': session.early_warning_count,
                    'dominant_flow_zone': dominant_flow,
                    'level_seconds': {
                        str(level): round(seconds, 1)
                        for level, seconds in session.level_seconds.items()
                    },
                },
                'evaluation': {
                    'level': level_label,
                    'description': description,
                },
                'events': list(session.events),
                'trace': list(session.focus_trace),
                'forecast': forecast,
                'flow': {
                    **flow,
                    'distribution': dict(flow_counts),
                },
                'method': (
                    '难度由滚动专注度、检测置信度、最近12次任务正确率和反应时间共同决定，'
                    '并使用8秒升级冷却与5秒恢复保护区避免难度来回跳动。'
                ),
            }

    def _record_performance(self, session, performance):
        if not performance:
            return
        trial_id = str(performance.get('trial_id') or '')
        if trial_id and trial_id == session.last_trial_id:
            return
        correct = bool(performance.get('correct'))
        reaction_ms = self._clip(performance.get('reaction_ms', 0), 0, 5000)
        session.trial_window.append(1.0 if correct else 0.0)
        if reaction_ms > 0:
            session.reaction_window.append(reaction_ms)
        if trial_id:
            session.last_trial_id = trial_id

    def _metrics(self, session):
        focuses = list(session.focus_window)
        confidences = list(session.confidence_window)
        trials = list(session.trial_window)
        reactions = list(session.reaction_window)
        return {
            'avg_focus': int(round(float(np.mean(focuses)))) if focuses else 0,
            'avg_confidence': int(round(float(np.mean(confidences)))) if confidences else 0,
            'accuracy': int(round(float(np.mean(trials)) * 100)) if trials else 0,
            'avg_reaction_ms': int(round(float(np.mean(reactions)))) if reactions else 0,
            'trial_count': len(trials),
            'focus_samples': len(focuses),
        }

    def _decide(self, session, now, state, metrics, forecast):
        if state == 'calibrating':
            return 'wait', '正在建立个人专注基线，暂不调整难度', False
        if state == 'absent':
            return 'wait', '面部未有效入镜，难度保持不变', False

        can_adjust = now - session.last_adjust_at >= 5.0
        if state in ('fatigued', 'distracted') and can_adjust:
            if state == 'fatigued' and session.level > 1:
                before = session.level
                session.level -= 1
                self._apply_adjustment(session, now, before, 'fatigue')
                session.safe_mode_until = now + 7.0
                return 'recover', '检测到持续疲劳，已降低负荷并开启7秒恢复保护区', True
            if state == 'distracted' and session.level > 1:
                before = session.level
                session.level -= 1
                self._apply_adjustment(session, now, before, 'distraction')
                session.safe_mode_until = now + 5.0
                return 'downgrade', '持续分心，已降低任务密度，帮助注意力重新稳定', True
            return 'recover', '检测到状态波动，保持低负荷并等待自主恢复', False

        recent_trials = list(session.trial_window)
        if len(recent_trials) >= 5 and sum(recent_trials[-5:]) / 5 < 0.55 and can_adjust:
            if session.level > 1:
                before = session.level
                session.level -= 1
                self._apply_adjustment(session, now, before, 'accuracy')
                session.safe_mode_until = now + 5.0
                return 'downgrade', '近期正确率低于55%，已降低一级难度', True

        if (
            state in ('focused', 'neutral')
            and forecast['risk_level'] == 'high'
            and now - session.last_anchor_at >= 12.0
        ):
            session.last_anchor_at = now
            session.early_warning_count += 1
            session.events.append(self._event(
                now,
                'preemptive_anchor',
                '预测到后续专注可能下降，触发一次前瞻性视线回归提示',
                session.level,
            ))
            return 'anchor', forecast['suggestion'], False

        focuses = list(session.focus_window)
        enough_focus = len(focuses) >= 8
        enough_trials = len(recent_trials) >= 5
        stable_focus = enough_focus and np.mean(focuses) >= 72 and np.percentile(focuses, 25) >= 58
        good_performance = enough_trials and np.mean(recent_trials[-5:]) >= 0.80
        confident = len(session.confidence_window) >= 8 and np.mean(session.confidence_window) >= 52
        if (
            now >= session.safe_mode_until
            and now - session.last_adjust_at >= 8.0
            and session.level < 5
            and stable_focus
            and good_performance
            and confident
        ):
            before = session.level
            session.level += 1
            self._apply_adjustment(session, now, before, 'upgrade')
            return 'upgrade', '专注和任务表现连续稳定，已提高一级任务难度', True

        return 'hold', '当前负荷与专注状态匹配，暂不调整', False

    def _forecast_focus(self, session):
        points = [float(point['focus']) for point in session.focus_trace[-10:]]
        if not points:
            return {
                'predicted_focus': 0,
                'slope_per_second': 0.0,
                'volatility': 0.0,
                'risk_score': 0,
                'risk_level': 'low',
                'confidence': 0,
                'horizon_seconds': 8,
                'suggestion': '需要更多连续数据才能进行前瞻判断',
            }

        values = np.asarray(points, dtype=float)
        slope = (
            float(np.polyfit(np.arange(len(values)), values, 1)[0])
            if len(values) >= 3 else 0.0
        )
        residual = (
            float(np.std(values - np.polyval(np.polyfit(np.arange(len(values)), values, 1), np.arange(len(values)))))
            if len(values) >= 3 else 0.0
        )
        predicted = float(np.clip(values[-1] + slope * 8.0, 0, 100))
        volatility = float(np.std(values))
        forecast_confidence = int(np.clip(
            len(values) / 10.0 * 55 + max(0.0, 1.0 - residual / 22.0) * 45,
            0,
            100,
        ))
        risk = (
            max(0.0, 68.0 - predicted) * 1.25
            + max(0.0, -slope) * 7.0
            + volatility * 0.30
        ) * (0.65 + forecast_confidence / 100 * 0.35)
        risk = self._clip(risk, 0, 100)
        if risk >= 62:
            risk_level = 'high'
            suggestion = '预测到注意力可能下降，先做一次视线回到中央的短时调整'
        elif risk >= 38:
            risk_level = 'medium'
            suggestion = '专注趋势有所波动，继续保持当前节奏并减少视线漂移'
        else:
            risk_level = 'low'
            suggestion = '未来状态预计稳定，当前节奏适合继续'
        return {
            'predicted_focus': int(round(predicted)),
            'slope_per_second': round(slope, 2),
            'volatility': round(volatility, 2),
            'risk_score': int(round(risk)),
            'risk_level': risk_level,
            'confidence': forecast_confidence,
            'horizon_seconds': 8,
            'suggestion': suggestion,
        }

    def _flow_insight(self, session, metrics):
        challenge = {1: 28, 2: 44, 3: 60, 4: 76, 5: 92}[session.level]
        response_window = DIFFICULTY_LEVELS[session.level]['response_window_ms']
        average_rt = metrics['avg_reaction_ms']
        speed = (
            float(np.clip(100.0 - average_rt / max(1, response_window) * 52.0, 0, 100))
            if average_rt else 58.0
        )
        skill = self._clip(
            metrics['accuracy'] * 0.52
            + metrics['avg_focus'] * 0.30
            + speed * 0.18,
            0,
            100,
        )
        gap = challenge - skill
        if metrics['trial_count'] < 3 or metrics['focus_samples'] < 5:
            zone, label, message = 'warming', '建立基线', '正在收集足够数据以判断任务要求是否合适'
        elif metrics['avg_focus'] < 55:
            zone, label, message = 'drift', '注意力漂移', '当前专注不足，系统会优先帮助回到任务'
        elif gap > 18:
            zone, label, message = 'overload', '任务偏难', '任务要求暂时高于当前表现，适合降低节奏'
        elif gap < -22:
            zone, label, message = 'underload', '任务偏易', '当前能力高于任务要求，可以提高挑战'
        elif abs(gap) <= 15 and metrics['avg_focus'] >= 65:
            zone, label, message = 'flow', '匹配良好', '任务要求与当前能力较匹配，保持当前节奏'
        else:
            zone, label, message = 'transition', '过渡区间', '状态正在靠近合适挑战区间'
        return {
            'zone': zone,
            'label': label,
            'message': message,
            'skill': int(round(skill)),
            'challenge': challenge,
            'gap': int(round(gap)),
        }

    def _apply_adjustment(self, session, now, before, reason):
        session.last_adjust_at = now
        session.max_level = max(session.max_level, session.level)
        action_label = {
            'upgrade': '提高难度',
            'fatigue': '疲劳降载',
            'distraction': '分心降载',
            'accuracy': '正确率降载',
        }[reason]
        session.events.append(self._event(
            now,
            reason,
            f'{action_label}：{DIFFICULTY_LEVELS[before]["name"]} → {DIFFICULTY_LEVELS[session.level]["name"]}',
            session.level,
        ))

    def _account_elapsed(self, session, now):
        if session.last_update_at is None:
            session.last_update_at = now
            return
        dt = max(0.0, min(1.5, now - session.last_update_at))
        session.level_seconds[session.level] += dt
        session.last_update_at = now

    def _cleanup(self, now):
        expired = [
            session_id
            for session_id, session in self._sessions.items()
            if not session.active and now - session.started_at > self._session_ttl_seconds
        ]
        for session_id in expired:
            self._sessions.pop(session_id, None)
        if len(self._sessions) > 64:
            oldest = sorted(self._sessions.items(), key=lambda item: item[1].started_at)
            for session_id, _ in oldest[:len(self._sessions) - 64]:
                self._sessions.pop(session_id, None)

    @staticmethod
    def _clip(value, lower, upper):
        try:
            number = float(value)
        except (TypeError, ValueError):
            number = lower
        if not math.isfinite(number):
            number = lower
        return max(lower, min(upper, number))

    @staticmethod
    def _event(now, event_type, message, level):
        return {
            't': round(now, 3),
            'type': event_type,
            'message': message,
            'difficulty': level,
        }
