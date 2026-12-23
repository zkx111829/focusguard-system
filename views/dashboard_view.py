from flask import session, jsonify, request, Blueprint
from models.achievement import AchievementModel
from models.checkin import CheckinModel
from models.task import TaskModel
from models.children import ChildrenModel
from models.training_record import TrainingRecordModel
from models.user import UserModel
from services.data_scope import resolve_data_scope, resolve_data_user_id
from datetime import datetime, timedelta

dashboard_bp = Blueprint('dashboard', __name__)

ach_model = AchievementModel()
checkin_model = CheckinModel()
task_model = TaskModel()
children_model = ChildrenModel()
record_model = TrainingRecordModel()
user_model = UserModel()


def _require_uid():
    return session.get('user_id')


def _login_required():
    return jsonify({'success': False, 'message': '请先登录'}), 401


@dashboard_bp.route('/api/checkin', methods=['POST'])
def do_checkin():
    uid = _require_uid()
    if not uid:
        return _login_required()
    uid = resolve_data_user_id()
    if not uid:
        return jsonify({'success': False, 'message': '所选孩子尚未绑定学生账号'}), 409
    data = request.json or {}
    scene_type = data.get('scene_type')
    score = data.get('score', 0)
    ok, msg = checkin_model.today_checkin(uid, scene_type, int(score))
    return jsonify({'success': ok, 'message': msg})


@dashboard_bp.route('/api/checkin/streak')
def get_streak():
    uid = _require_uid()
    if not uid:
        return jsonify({
            'success': False, 'message': '请先登录',
            'streak_days': 0, 'recent_30': [], 'total_checkins': 0,
        }), 401
    data_uid = resolve_data_user_id()
    if not data_uid:
        return jsonify({'success': True, 'streak_days': 0, 'recent_30': [], 'total_checkins': 0})
    uid = data_uid
    return jsonify({
        'success': True,
        'streak_days': checkin_model.get_streak(uid),
        'recent_30': checkin_model.get_checkin_dates(uid),
        'total_checkins': len(checkin_model.get_recent_checkins(uid, 365))
    })


@dashboard_bp.route('/api/checkin/calendar')
def get_calendar():
    uid = _require_uid()
    if not uid:
        return jsonify({'success': False, 'message': '请先登录', 'dates': []}), 401
    uid = resolve_data_user_id()
    if not uid:
        return jsonify({'success': True, 'month': request.args.get('month', datetime.now().strftime('%Y-%m')), 'dates': []})
    month = request.args.get('month', datetime.now().strftime('%Y-%m'))
    return jsonify({
        'success': True,
        'month': month,
        'dates': checkin_model.get_checkin_dates(uid, month)
    })


@dashboard_bp.route('/api/achievements')
def get_achievements():
    uid = _require_uid()
    if not uid:
        return jsonify({'success': False, 'message': '请先登录', 'achievements': []}), 401
    uid = resolve_data_user_id()
    if not uid:
        return jsonify({'success': True, 'total': 0, 'unlocked_count': 0, 'total_points': 0, 'achievements': []})
    all_achs = ach_model.get_user_achievements(uid)
    unlocked = [a for a in all_achs if a.get('unlocked_at')]
    return jsonify({
        'success': True,
        'total': len(all_achs),
        'unlocked_count': len(unlocked),
        'total_points': ach_model.get_total_points(uid),
        'achievements': all_achs
    })


@dashboard_bp.route('/api/tasks/today')
def get_tasks():
    uid = _require_uid()
    if not uid:
        return jsonify({'success': False, 'message': '请先登录', 'tasks': []}), 401
    uid = resolve_data_user_id()
    tasks = task_model.get_today_progress(uid) if uid else []
    pending = [t for t in tasks if t['status'] != 'completed']
    return jsonify({
        'success': True,
        'tasks': tasks,
        'pending_count': len(pending),
        'completed_count': len(tasks) - len(pending)
    })


@dashboard_bp.route('/api/dashboard/student')
def student_dashboard():
    uid = _require_uid()
    if not uid:
        return jsonify({
            'success': False, 'message': '请先登录',
            'today': {'training_count': 0, 'best_score': 0, 'task_completed': 0, 'task_total': 0},
            'week': {'avg_score': 0, 'total_sessions': 0},
            'streak_days': 0, 'total_points': 0,
            'achievements_unlocked': 0, 'achievements_total': 0,
            'tasks': [], 'chart_data': [],
        }), 401

    uid = resolve_data_user_id()
    if not uid:
        return jsonify({
            'success': True,
            'today': {'training_count': 0, 'best_score': 0, 'task_completed': 0, 'task_total': 0},
            'week': {'avg_score': 0, 'total_sessions': 0},
            'streak_days': 0, 'total_points': 0,
            'achievements_unlocked': 0, 'achievements_total': 0,
            'tasks': [], 'chart_data': [],
        })
    db = record_model.db
    today_records = db.execute_query(
        "SELECT * FROM training_records WHERE user_id=? AND DATE(created_at)=DATE('now') ORDER BY created_at",
        (uid,)
    )
    today_count = len(today_records)
    today_best = max((r['score'] for r in today_records), default=0)

    week_start = (datetime.now() - timedelta(days=6)).strftime('%Y-%m-%d')
    week_records = db.execute_query(
        "SELECT * FROM training_records WHERE user_id=? AND DATE(created_at) >= ?",
        (uid, week_start)
    )
    week_scores = [r['score'] for r in week_records]
    week_avg = round(sum(week_scores) / len(week_scores), 1) if week_scores else 0

    streak = checkin_model.get_streak(uid)
    tasks = task_model.get_today_progress(uid)
    completed_tasks = [t for t in tasks if t['status'] == 'completed']

    all_achs = ach_model.get_user_achievements(uid)
    unlocked = [a for a in all_achs if a.get('unlocked_at')]

    return jsonify({
        'success': True,
        'today': {
            'training_count': today_count,
            'best_score': today_best,
            'task_completed': len(completed_tasks),
            'task_total': len(tasks),
        },
        'week': {
            'avg_score': week_avg,
            'total_sessions': len(week_records),
        },
        'streak_days': streak,
        'total_points': ach_model.get_total_points(uid),
        'achievements_unlocked': len(unlocked),
        'achievements_total': len(all_achs),
        'tasks': tasks,
        'chart_data': week_scores[-10:]
    })


@dashboard_bp.route('/api/dashboard/parent')
def parent_dashboard():
    uid = _require_uid()
    if not uid:
        return jsonify({'success': False, 'message': '请先登录', 'children': [], 'summary': {}, 'by_type': [], 'recent_records': [], 'achievements': []}), 401

    scope = resolve_data_scope()
    children = children_model.list(uid)
    data_uid = scope.get('data_user_id')
    active_child = scope.get('child')

    stats = record_model.get_statistics(data_uid) if data_uid else []
    all_records = record_model.get_user_records(data_uid, 1000) if data_uid else []
    records = all_records[:7]

    total_sessions = sum(s['total_count'] for s in stats)
    total_duration = sum(s['total_duration'] or 0 for s in stats)
    if total_sessions > 0:
        avg_score = sum((s['avg_score'] or 0) * s['total_count'] for s in stats) / total_sessions
    else:
        avg_score = 0
    active_days = len({str(record.get('created_at') or '')[:10] for record in all_records if record.get('created_at')})

    messages_pending = 0
    import sqlite3, os
    try:
        db_path = os.environ.get('DATABASE_PATH', os.path.join(os.path.dirname(__file__), '..', 'instance', 'focusguard.db'))
        c = sqlite3.connect(db_path)
        c.row_factory = sqlite3.Row
        messages_pending = c.execute("SELECT COUNT(*) FROM messages WHERE user_id=? AND status='pending'", (uid,)).fetchone()[0]
        c.close()
    except Exception:
        pass

    return jsonify({
        'success': True,
        'account': {'id': uid, 'username': scope.get('user', {}).get('username')},
        'children': children,
        'active_child': active_child,
        'linked': bool(data_uid),
        'statistics': {
            'total_trainings': total_sessions,
            'avg_score': round(avg_score, 1),
        },
        'summary': {
            'total_sessions': total_sessions,
            'total_duration_min': round(total_duration / 60, 1),
            'avg_score': round(avg_score, 1),
            'active_days': active_days,
            'messages_pending': messages_pending,
        },
        'by_type': stats,
        'recent_records': records,
        'achievements': ach_model.get_user_achievements(data_uid) if data_uid else []
    })


@dashboard_bp.route('/api/children', methods=['GET', 'POST'])
def children_api():
    uid = _require_uid()
    if not uid:
        return _login_required()
    if request.method == 'GET':
        return jsonify({'success': True, 'children': children_model.list(uid)})
    else:
        d = request.json or {}
        username = str(d.get('student_username') or '').strip()
        if not username:
            return jsonify({'success': False, 'error': '请填写孩子已经注册的登录账号'}), 400
        existing = user_model.get_user_by_username(username)
        if not existing:
            return jsonify({'success': False, 'error': f'没有找到登录账号“{username}”，请确认孩子已注册'}), 404
        if existing.get('child_id') is not None:
            return jsonify({'success': False, 'error': f'账号“{username}”已经绑定了其他孩子档案'}), 409
        name = str(d.get('name') or '宝贝').strip()[:30]
        age = max(3, min(18, int(d.get('age', 7))))
        rid = children_model.create(
            uid, name, age,
            d.get('gender', '男'), d.get('grade'), d.get('hobbies'), d.get('notes')
        )
        bound = user_model.link_existing_student_to_child(rid, name, age, username)
        if not bound.get('success'):
            children_model.delete(rid, uid)
            return jsonify({'success': False, 'error': bound.get('error') or '学生账号绑定失败'}), 400
        return jsonify({
            'success': True, 'child_id': rid,
            'student_user_id': bound.get('user_id'),
            'student_username': bound.get('username'),
        })


@dashboard_bp.route('/api/children/<int:child_id>', methods=['PUT', 'DELETE'])
def child_detail(child_id):
    uid = _require_uid()
    if not uid:
        return _login_required()
    if request.method == 'DELETE':
        child = children_model.get(child_id, uid)
        if not child:
            return jsonify({'success': False, 'error': '孩子档案不存在'}), 404
        if child.get('student_user_id'):
            user_model.db.execute_update(
                "UPDATE users SET child_id=NULL WHERE id=? AND child_id=?",
                (child['student_user_id'], child_id),
            )
        children_model.delete(child_id, uid)
        return jsonify({'success': True})
    d = request.json or {}
    child = children_model.get(child_id, uid)
    if not child:
        return jsonify({'success': False, 'error': '孩子档案不存在'}), 404
    username = str(d.get('student_username') or '').strip()
    if child.get('student_user_id') or username:
        bound = user_model.link_existing_student_to_child(
            child_id,
            str(d.get('name') or child.get('name') or '宝贝')[:30],
            max(3, min(18, int(d.get('age') or child.get('age') or 7))),
            username or child.get('student_username') or '',
        )
        if not bound.get('success'):
            return jsonify({'success': False, 'error': bound.get('error') or '学生账号绑定失败'}), 400
    d.pop('student_username', None)
    children_model.update(child_id, uid, **d)
    updated = children_model.get(child_id, uid)
    return jsonify({
        'success': True,
        'student_username': updated.get('student_username') if updated else None,
        'linked': bool(updated and updated.get('student_user_id')),
    })


@dashboard_bp.route('/api/parent/active-child', methods=['POST'])
def parent_active_child():
    uid = _require_uid()
    if not uid:
        return _login_required()
    data = request.get_json(silent=True) or {}
    try:
        child_id = int(data.get('child_id'))
    except (TypeError, ValueError):
        return jsonify({'success': False, 'error': '无效的孩子档案'}), 400
    child = children_model.get(child_id, uid)
    if not child:
        return jsonify({'success': False, 'error': '孩子档案不存在'}), 404
    session['active_child_id'] = child_id
    return jsonify({
        'success': True,
        'child': child,
        'linked': bool(child.get('student_user_id')),
        'student_user_id': child.get('student_user_id'),
        'student_username': child.get('student_username'),
    })


def register_views(app):
    app.register_blueprint(dashboard_bp)
