from flask import session, jsonify, request, Blueprint
from models.training_record import TrainingRecordModel
from models.achievement import AchievementModel
from models.checkin import CheckinModel
from models.task import TaskModel
from utils.helpers import generate_math_question, generate_schulte_grid, calculate_score
from datetime import datetime, timedelta

training_bp = Blueprint('training', __name__)

record_model = TrainingRecordModel()
ach_model = AchievementModel()
checkin_model = CheckinModel()
task_model = TaskModel()


@training_bp.route('/api/save-training', methods=['POST'])
def save_training():
    uid = session.get('user_id')
    if not uid:
        return jsonify({'success': False, 'message': '请先登录后再保存训练记录'}), 401
    data = request.json or {}
    scene_type = data.get('scene_type', data.get('game', ''))
    if scene_type not in {'schulte', 'anti', 'exec', 'math', 'adaptive'}:
        return jsonify({'success': False, 'message': '无效的训练类型'}), 400
    try:
        score = max(0, min(100, int(round(float(data.get('score', 0))))))
        duration = max(1, min(6 * 60 * 60, int(round(float(data.get('duration', 0))))))
    except (TypeError, ValueError):
        return jsonify({'success': False, 'message': '训练得分或时长格式无效'}), 400
    details = data.get('details')

    rid = record_model.add_record(uid, scene_type, score, duration, details)

    new_achs = []
    stats = record_model.get_statistics(uid)
    total_count = sum(int(s['total_count'] or 0) for s in stats)
    new_achs += ach_model.check_and_unlock(uid, 'session_count', total_count)
    new_achs += ach_model.check_and_unlock(uid, 'high_score', score)

    total_duration_sec = sum(s['total_duration'] or 0 for s in stats)
    new_achs += ach_model.check_and_unlock(uid, 'duration', int(total_duration_sec / 60))

    scene_map = {'schulte': 'schulte', 'anti': 'anti', 'exec': 'exec', 'math': 'exec'}
    checkin_model.today_checkin(uid, scene_map.get(scene_type, scene_type), score)

    updated_tasks = task_model.update_progress(uid, scene_type, score)
    streak = checkin_model.get_streak(uid)
    new_achs += ach_model.check_and_unlock(uid, 'streak', streak)

    return jsonify({
        'success': True,
        'record_id': rid,
        'new_achievements': [{'code': a['code'], 'title': a['title'], 'icon': a['icon']} for a in new_achs],
        'current_streak': streak,
        'task_updates': updated_tasks
    })


@training_bp.route('/api/training-records')
def get_training_records():
    uid = session.get('user_id')
    if not uid:
        return jsonify({'success': False, 'message': '请先登录', 'records': []}), 401
    records = record_model.get_user_records(uid, 100)
    return jsonify(records)


@training_bp.route('/api/math-question')
def math_question():
    return jsonify(generate_math_question())


@training_bp.route('/api/schulte-grid')
def schulte_grid():
    size = int(request.args.get('size', 3))
    return jsonify({'grid': generate_schulte_grid(size), 'size': size})


@training_bp.route('/api/focus-plan/today')
def focus_plan_today():
    uid = session.get('user_id')
    if not uid:
        return jsonify({'success': False, 'message': '请先登录'}), 401
    records = record_model.get_user_records(uid, 200)
    today = datetime.now()
    today_key = today.strftime('%Y-%m-%d')
    recent_start = (today - timedelta(days=29)).strftime('%Y-%m-%d')

    recent = []
    today_records = []
    for record in records:
        created_at = str(record.get('created_at') or '')
        record_date = created_at[:10]
        scored = {
            'scene_type': 'exec' if record.get('scene_type') == 'math' else record.get('scene_type'),
            'score': int(record.get('score') or 0),
            'duration': int(record.get('duration') or 0),
            'date': record_date,
        }
        if record_date >= recent_start:
            recent.append(scored)
        if record_date == today_key:
            today_records.append(scored)

    scene_meta = {
        'schulte': {
            'title': '视觉专注',
            'description': '舒尔特方格与快速定位',
            'route': '/game/schulte',
            'minutes': 8,
        },
        'anti': {
            'title': '抑制控制',
            'description': '抗干扰听辨与停止信号',
            'route': '/game/anti',
            'minutes': 10,
        },
        'exec': {
            'title': '执行切换',
            'description': '规则切换与任务规划',
            'route': '/game/exec',
            'minutes': 8,
        },
    }

    scene_scores = {scene: [] for scene in scene_meta}
    for record in recent:
        scene = record['scene_type']
        if scene in scene_scores:
            scene_scores[scene].append(record['score'])
    scene_averages = {
        scene: sum(scores) / len(scores)
        for scene, scores in scene_scores.items()
        if scores
    }
    weakest_scene = min(scene_averages, key=scene_averages.get) if scene_averages else None

    recent_avg = (
        sum(record['score'] for record in recent) / len(recent)
        if recent else 0
    )
    if recent_avg < 62:
        difficulty = '基础'
        target_score = 60
    elif recent_avg < 78:
        difficulty = '进阶'
        target_score = 70
    else:
        difficulty = '挑战'
        target_score = 80

    ordered_scenes = sorted(
        scene_meta,
        key=lambda scene: (
            scene_averages[scene] if scene in scene_averages else -1
        ),
    )

    tasks = []
    for index, scene in enumerate(ordered_scenes, start=1):
        meta = scene_meta[scene]
        scores = scene_scores[scene]
        avg = round(sum(scores) / len(scores), 1) if scores else None
        completed_today = sum(
            1 for record in today_records
            if record['scene_type'] == scene and record['score'] >= target_score
        )
        if avg is None:
            reason = '尚未建立这项能力的训练基线'
        elif scene == weakest_scene:
            reason = f'近30天平均 {avg} 分，是当前优先补强方向'
        elif completed_today:
            reason = '今日目标已完成，可进行巩固练习'
        else:
            reason = f'近30天平均 {avg} 分，用于保持能力均衡'
        tasks.append({
            'id': scene,
            'order': index,
            'title': meta['title'],
            'description': meta['description'],
            'route': meta['route'],
            'minutes': meta['minutes'],
            'target_score': target_score,
            'completed': completed_today > 0,
            'completed_count': completed_today,
            'recent_average': avg,
            'reason': reason,
        })

    completed_count = sum(1 for task in tasks if task['completed'])
    active_days = len({record['date'] for record in recent if record['date']})
    streak = checkin_model.get_streak(uid)
    readiness = int(round(
        recent_avg * 0.6
        + min(100, active_days / 30 * 100) * 0.25
        + min(100, streak / 7 * 100) * 0.15
    )) if recent else 0

    return jsonify({
        'success': True,
        'date': today_key,
        'plan': {
            'difficulty': difficulty,
            'target_score': target_score,
            'completed_count': completed_count,
            'total_count': len(tasks),
            'progress': round(completed_count / len(tasks) * 100),
            'tasks': tasks,
        },
        'insight': {
            'recent_average': round(recent_avg, 1),
            'active_days': active_days,
            'streak': streak,
            'readiness': readiness,
            'recent_sessions': len(recent),
            'today_sessions': len(today_records),
        },
    })


def register_views(app):
    app.register_blueprint(training_bp)
