from flask import session, jsonify, request, Blueprint
from models.message import MessageModel
from models.knowledge import KnowledgeModel
from models.training_record import TrainingRecordModel
from models.user import UserModel
from models.children import ChildrenModel
from models.observation import ObservationModel
from models.family_goal import FamilyGoalModel
from models.family_message import FamilyMessageModel
from services.data_scope import resolve_data_scope, resolve_data_user_id
from utils.reports import ReportGenerator
from flask import send_file
import json
from datetime import datetime, timedelta
from pathlib import Path

content_bp = Blueprint('content', __name__)

message_model = MessageModel()
knowledge_model = KnowledgeModel()
record_model = TrainingRecordModel()
user_model = UserModel()
children_model = ChildrenModel()
observation_model = ObservationModel()
family_goal_model = FamilyGoalModel()
family_message_model = FamilyMessageModel()


@content_bp.route('/api/knowledge')
def get_knowledge():
    category = request.args.get('category')
    if category:
        content = knowledge_model.get_by_category(category)
    else:
        content = knowledge_model.get_all()
    if not content:
        content = [
            {'title': 'ADHD认知普及', 'content': '注意缺陷多动障碍(ADHD)是常见的神经发育障碍...', 'source': '国家卫健委', 'category': 'basic'},
            {'title': 'DSM-5诊断标准', 'content': 'ADHD诊断需满足...', 'source': '美国精神医学学会', 'category': 'basic'},
        ]
    return jsonify({'success': True, 'content': content})


@content_bp.route('/api/knowledge/search')
def search_knowledge():
    keyword = request.args.get('keyword', '')
    results = knowledge_model.search(keyword)
    return jsonify({'success': True, 'results': results})


@content_bp.route('/api/send-message', methods=['POST'])
def send_message():
    uid = session.get('user_id')
    if not uid:
        return jsonify({'success': False, 'error': '请先登录'}), 401
    data = request.json or {}
    content = data.get('content')
    if not content:
        return jsonify({'success': False, 'error': '消息内容不能为空'}), 400
    msg_id = message_model.send_message(uid, content)
    return jsonify({'success': True, 'message_id': msg_id})


@content_bp.route('/api/user-messages')
def user_messages():
    uid = session.get('user_id')
    if not uid:
        return jsonify({'success': False, 'error': '未登录'}), 401
    messages = message_model.get_user_messages(uid)
    return jsonify({'success': True, 'messages': messages})


@content_bp.route('/api/consult/advisor', methods=['POST'])
def consult_advisor():
    data = request.get_json(silent=True) or {}
    message = str(data.get('message') or '').strip()
    if not message:
        return jsonify({'success': False, 'error': '请输入咨询内容'}), 400

    data_uid = resolve_data_user_id()
    records = record_model.get_user_records(data_uid, 100) if data_uid else []
    today = datetime.now().date()
    recent = []
    for record in records:
        raw_date = str(record.get('created_at') or '')[:10]
        try:
            record_date = datetime.strptime(raw_date, '%Y-%m-%d').date()
        except ValueError:
            continue
        if (today - record_date).days <= 30:
            recent.append({
                'scene_type': 'exec' if record.get('scene_type') == 'math' else record.get('scene_type'),
                'score': int(record.get('score') or 0),
            })

    scene_names = {
        'schulte': '视觉专注',
        'anti': '抑制控制',
        'exec': '执行切换',
    }
    scene_scores = {}
    for record in recent:
        scene = record['scene_type']
        if scene in scene_names:
            scene_scores.setdefault(scene, []).append(record['score'])
    weak_scene = None
    if scene_scores:
        weak_scene = min(scene_scores, key=lambda scene: sum(scene_scores[scene]) / len(scene_scores[scene]))
    recent_avg = round(sum(record['score'] for record in recent) / len(recent), 1) if recent else 0

    urgent_terms = ('自杀', '不想活', '自伤', '割腕', '伤害自己', '伤害别人', '呼吸困难', '抽搐', '昏迷')
    risk_level = 'urgent' if any(term in message for term in urgent_terms) else 'normal'

    topic_rules = [
        {
            'id': 'homework',
            'keywords': ('作业', '拖延', '磨蹭', '启动', '写不完'),
            'title': '先把作业启动难度降下来',
            'reply': '作业拖延通常同时涉及任务启动、时间估计和干扰控制。先不要用延长学习时间解决，而是把开始动作缩小，并把任务拆成能够勾选的小段。',
            'actions': ['先约定只完成5分钟，成功后再决定是否继续', '把手机移出学习区域，使用单独的计时器', '每次只展示下一小段任务，完成后立即反馈'],
            'articles': ('homework-routine', 'time-management', 'executive-scaffolds'),
        },
        {
            'id': 'attention',
            'keywords': ('走神', '分心', '专注', '上课', '注意力'),
            'title': '先区分注意困难发生在哪个环节',
            'reply': '走神可能来自任务不清晰、环境干扰、疲劳或注意调节困难。建议记录一周内最常出现的三个场景，再选择一个环境或任务调整，不要同时增加大量训练。',
            'actions': ['记录分心前发生了什么以及持续多久', '课堂任务配合简短书面提示和前排座位', '家庭训练每次5到15分钟，以可成功为原则'],
            'articles': ('attention-profile', 'attention-principles', 'family-focus-games'),
        },
        {
            'id': 'emotion',
            'keywords': ('情绪', '发脾气', '暴躁', '哭', '冲动', '摔东西', '生气'),
            'title': '先处理情绪强度，再处理具体问题',
            'reply': '情绪高涨时进行长篇说教通常效果有限。先用短句描述事实、保证安全并降低刺激，等情绪下降后再讨论一个可替代行为。',
            'actions': ['提前约定一个可以使用的暂停词', '共情感受的同时保留不伤害他人的边界', '平静时演练下一次的降级方式'],
            'articles': ('emotion-coaching', 'meltdown-recovery', 'parent-stress'),
        },
        {
            'id': 'sleep',
            'keywords': ('睡眠', '睡觉', '失眠', '困', '打鼾', '晚睡'),
            'title': '先恢复稳定睡眠节律',
            'reply': '睡眠不足会直接影响注意、冲动和情绪。先固定起床时间并建立简短睡前流程，再观察两到三周变化。',
            'actions': ['固定每天起床时间', '睡前半小时关闭高刺激内容', '记录入睡、夜醒与白天困倦情况'],
            'articles': ('sleep-rhythm', 'movement-breaks', 'attention-profile'),
        },
        {
            'id': 'school',
            'keywords': ('老师', '学校', '课堂', '家校', '座位', '同学'),
            'title': '把学校需求转成具体调整',
            'reply': '与老师沟通时，先同步事实和功能影响，再提出两到三个下周就能尝试的具体调整，并约定复盘时间。',
            'actions': ['准备孩子最难参与的三类课堂场景', '提出座位、任务呈现或作业拆分等具体支持', '两周后根据观察记录复盘'],
            'articles': ('school-support', 'teacher-communication', 'homework-routine'),
        },
        {
            'id': 'medication',
            'keywords': ('药', '药物', '吃药', '副作用', '诊断'),
            'title': '药物和诊断需要专业评估',
            'reply': '是否用药取决于症状严重度、功能影响、年龄和共病情况，需要专业医生评估。家长可以记录睡眠、食欲、情绪和注意表现，为复诊提供信息。',
            'actions': ['核实医生和机构的正规资质', '不自行增减药量或借用他人药物', '用连续一到两周记录观察效果和不良反应'],
            'articles': ('medication-faq', 'assessment', 'resource-selection'),
        },
        {
            'id': 'screen',
            'keywords': ('手机', '屏幕', '电视', '游戏', '短视频', '刷手机'),
            'title': '管理屏幕的结束过程比单纯计时更重要',
            'reply': '屏幕冲突常发生在结束阶段。提前预告、使用计时器和固定结束后活动，通常比突然没收更有效。',
            'actions': ['区分学习、沟通和娱乐屏幕用途', '结束前五分钟提醒并使用固定结束流程', '保护睡前和户外活动时间'],
            'articles': ('screen-use', 'reward-system', 'homework-routine'),
        },
        {
            'id': 'assessment',
            'keywords': ('评估', '确诊', '是不是ADHD', '多动症', '诊断标准'),
            'title': '评估应综合多个场景的信息',
            'reply': '规范评估会结合发育史、家庭与学校观察、标准化量表和功能损害，并排除睡眠、焦虑、学习困难等其他因素。',
            'actions': ['记录困难出现的时间、场景和频率', '向老师收集具体课堂观察', '到儿童精神科、发育行为儿科或有资质的心理机构评估'],
            'articles': ('assessment', 'adhd-basics', 'girls-adhd'),
        },
    ]
    selected = None
    best_matches = 0
    for rule in topic_rules:
        matches = sum(1 for keyword in rule['keywords'] if keyword.lower() in message.lower())
        if matches > best_matches:
            best_matches = matches
            selected = rule

    if selected is None:
        selected = {
            'id': 'general',
            'title': '先把问题变成可观察、可执行的目标',
            'reply': '可以补充孩子的年龄、问题最常出现的场景、持续多久，以及家庭已经尝试过的方法。信息越具体，越容易找到下一步。',
            'actions': ['描述一个最近发生的具体场景', '记录问题对学习、睡眠或家庭关系的影响', '一次只选择一个最优先目标'],
            'articles': ('adhd-basics', 'positive-support', 'attention-profile'),
        }

    if risk_level == 'urgent':
        selected = {
            'id': 'urgent',
            'title': '当前描述可能涉及安全风险',
            'reply': '如果孩子或家长存在伤害自己、伤害他人或严重身体不适的情况，请立即联系当地急救、儿科急诊或可信赖的专业人员，不要只依赖线上建议。',
            'actions': ['先确保身边有成人陪伴并移开危险物品', '联系当地急救或专业危机支持', '不要让孩子独处等待情况自行缓解'],
            'articles': ('meltdown-recovery', 'parent-stress'),
        }

    knowledge_path = Path(__file__).resolve().parents[1] / 'static' / 'data' / 'parent_knowledge.json'
    article_map = {}
    try:
        knowledge = json.loads(knowledge_path.read_text(encoding='utf-8'))
        article_map = {article['id']: article for article in knowledge.get('articles', [])}
    except (OSError, ValueError):
        pass
    related = [
        {'id': article_id, 'title': article_map[article_id]['title']}
        for article_id in selected['articles']
        if article_id in article_map
    ]

    context = None
    if recent:
        context = f'近30天共记录{len(recent)}次训练，平均{recent_avg}分。'
        if weak_scene:
            context += f'目前平均表现相对较低的是{scene_names[weak_scene]}。'
        context += '可结合这个数据选择优先练习方向。'

    return jsonify({
        'success': True,
        'source': 'local-advisor',
        'risk_level': risk_level,
        'topic': selected['id'],
        'title': selected['title'],
        'reply': selected['reply'],
        'actions': selected['actions'],
        'related_articles': related,
        'context': context,
        'disclaimer': '本建议用于家庭教育参考，不替代医疗诊断、心理评估或个体化治疗。',
    })


@content_bp.route('/api/parent/observations', methods=['GET', 'POST'])
def parent_observations():
    uid = session.get('user_id')
    if not uid:
        return jsonify({'success': False, 'error': '请先登录'}), 401
    if request.method == 'GET':
        return jsonify({
            'success': True,
            'observations': observation_model.list(uid),
            'children': children_model.list(uid),
        })

    data = request.get_json(silent=True) or {}
    behavior_type = str(data.get('behavior_type') or '').strip()
    allowed_types = {
        'attention': '注意力',
        'homework': '作业',
        'emotion': '情绪',
        'sleep': '睡眠',
        'social': '社交',
        'routine': '生活流程',
    }
    if behavior_type not in allowed_types:
        return jsonify({'success': False, 'error': '请选择有效的观察类型'}), 400

    try:
        parsed_observation_date = datetime.strptime(
            str(data.get('observation_date') or datetime.now().strftime('%Y-%m-%d')),
            '%Y-%m-%d',
        )
        if parsed_observation_date.date() > datetime.now().date():
            return jsonify({'success': False, 'error': '观察日期不能晚于今天'}), 400
        observation_date = parsed_observation_date.strftime('%Y-%m-%d')
    except ValueError:
        return jsonify({'success': False, 'error': '日期格式不正确'}), 400

    severity = max(1, min(5, int(data.get('severity') or 3)))
    duration_minutes = max(0, min(1440, int(data.get('duration_minutes') or 0)))
    outcome = data.get('outcome') if data.get('outcome') in ('improved', 'same', 'worsened') else 'same'
    child_id = data.get('child_id')
    if child_id not in (None, '', 0, '0'):
        try:
            child_id = int(child_id)
        except (TypeError, ValueError):
            child_id = None
        owned_ids = {child['id'] for child in children_model.list(uid)}
        if child_id not in owned_ids:
            return jsonify({'success': False, 'error': '孩子档案不存在'}), 400
    else:
        child_id = None

    observation_id = observation_model.create(
        uid,
        observation_date,
        behavior_type,
        severity,
        duration_minutes,
        str(data.get('trigger_context') or '').strip()[:1000],
        str(data.get('parent_response') or '').strip()[:1000],
        outcome,
        str(data.get('note') or '').strip()[:2000],
        child_id,
    )
    return jsonify({
        'success': True,
        'observation_id': observation_id,
        'message': '观察记录已保存',
    })


@content_bp.route('/api/parent/observations/<int:observation_id>', methods=['DELETE'])
def delete_parent_observation(observation_id):
    uid = session.get('user_id')
    if not uid:
        return jsonify({'success': False, 'error': '请先登录'}), 401
    observation_model.delete(observation_id, uid)
    return jsonify({'success': True})


@content_bp.route('/api/parent/goals', methods=['GET', 'POST'])
def parent_goals():
    uid = session.get('user_id')
    if not uid:
        return jsonify({'success': False, 'error': '请先登录'}), 401
    today = datetime.now().date()

    if request.method == 'GET':
        records = record_model.get_user_records(uid, 1000)
        goals = family_goal_model.list(uid)
        for goal in goals:
            start_date = goal['start_date']
            end_date = goal['end_date']
            period_records = [
                record for record in records
                if start_date <= str(record.get('created_at') or '')[:10] <= end_date
            ]
            scores = [int(record.get('score') or 0) for record in period_records]
            sessions = len(period_records)
            average = round(sum(scores) / sessions, 1) if sessions else 0
            session_progress = min(100, round(sessions / max(1, goal['target_sessions']) * 100))
            average_progress = min(100, round(average / max(1, goal['target_average']) * 100))
            try:
                days_left = (
                    datetime.strptime(end_date, '%Y-%m-%d').date() - today
                ).days
            except ValueError:
                days_left = 0
            completed = (
                sessions >= goal['target_sessions']
                and average >= goal['target_average']
            )
            goal['progress'] = {
                'sessions': sessions,
                'average': average,
                'session_percent': session_progress,
                'average_percent': average_progress,
                'overall_percent': round((session_progress + average_progress) / 2),
                'days_left': days_left,
                'completed': completed,
                'expired': days_left < 0 and not completed,
            }
        return jsonify({
            'success': True,
            'goals': goals,
            'children': children_model.list(uid),
        })

    data = request.get_json(silent=True) or {}
    title = str(data.get('title') or '').strip()
    if not title:
        return jsonify({'success': False, 'error': '请输入目标名称'}), 400
    try:
        start_date = datetime.strptime(
            str(data.get('start_date') or today.strftime('%Y-%m-%d')),
            '%Y-%m-%d',
        ).date()
        end_date = datetime.strptime(
            str(data.get('end_date') or (today + timedelta(days=7)).strftime('%Y-%m-%d')),
            '%Y-%m-%d',
        ).date()
    except ValueError:
        return jsonify({'success': False, 'error': '日期格式不正确'}), 400
    if end_date < start_date:
        return jsonify({'success': False, 'error': '结束日期不能早于开始日期'}), 400
    target_sessions = max(1, min(99, int(data.get('target_sessions') or 5)))
    target_average = max(1, min(100, int(data.get('target_average') or 70)))
    child_id = data.get('child_id')
    if child_id not in (None, '', 0, '0'):
        try:
            child_id = int(child_id)
        except (TypeError, ValueError):
            return jsonify({'success': False, 'error': '孩子档案无效'}), 400
        if child_id not in {child['id'] for child in children_model.list(uid)}:
            return jsonify({'success': False, 'error': '孩子档案不存在'}), 400
    else:
        child_id = None

    goal_id = family_goal_model.create(
        uid,
        title[:80],
        target_sessions,
        target_average,
        start_date.strftime('%Y-%m-%d'),
        end_date.strftime('%Y-%m-%d'),
        str(data.get('reward') or '').strip()[:200],
        str(data.get('notes') or '').strip()[:1000],
        child_id,
    )
    return jsonify({'success': True, 'goal_id': goal_id, 'message': '家庭目标已创建'})


@content_bp.route('/api/parent/goals/<int:goal_id>', methods=['PUT', 'DELETE'])
def parent_goal_detail(goal_id):
    uid = session.get('user_id')
    if not uid:
        return jsonify({'success': False, 'error': '请先登录'}), 401
    if request.method == 'DELETE':
        family_goal_model.delete(goal_id, uid)
    else:
        family_goal_model.archive(goal_id, uid)
    return jsonify({'success': True})


@content_bp.route('/api/family/messages', methods=['GET', 'POST'])
def family_messages():
    uid = session.get('user_id')
    if not uid:
        return jsonify({'success': False, 'error': '请先登录'}), 401
    if request.method == 'GET':
        return jsonify({
            'success': True,
            'messages': family_message_model.list(uid),
            'children': children_model.list(uid),
        })

    data = request.get_json(silent=True) or {}
    content = str(data.get('content') or '').strip()
    if not content:
        return jsonify({'success': False, 'error': '请输入鼓励或提醒内容'}), 400
    message_type = data.get('message_type')
    if message_type not in ('encouragement', 'reminder', 'rest', 'achievement'):
        message_type = 'encouragement'
    try:
        deliver_date = datetime.strptime(
            str(data.get('deliver_date') or datetime.now().strftime('%Y-%m-%d')),
            '%Y-%m-%d',
        ).strftime('%Y-%m-%d')
    except ValueError:
        return jsonify({'success': False, 'error': '日期格式不正确'}), 400
    child_id = data.get('child_id')
    if child_id not in (None, '', 0, '0'):
        try:
            child_id = int(child_id)
        except (TypeError, ValueError):
            return jsonify({'success': False, 'error': '孩子档案无效'}), 400
        if child_id not in {child['id'] for child in children_model.list(uid)}:
            return jsonify({'success': False, 'error': '孩子档案不存在'}), 400
    else:
        child_id = None

    message_id = family_message_model.create(
        uid,
        content[:1000],
        message_type,
        deliver_date,
        child_id,
    )
    return jsonify({'success': True, 'message_id': message_id})


@content_bp.route('/api/family/messages/latest')
def latest_family_message():
    uid = session.get('user_id')
    if not uid:
        return jsonify({'success': False, 'error': '请先登录', 'message': None}), 401
    return jsonify({
        'success': True,
        'message': family_message_model.latest(uid),
    })


@content_bp.route('/api/family/messages/<int:message_id>', methods=['PUT', 'DELETE'])
def family_message_detail(message_id):
    uid = session.get('user_id')
    if not uid:
        return jsonify({'success': False, 'error': '请先登录'}), 401
    if request.method == 'DELETE':
        family_message_model.delete(message_id, uid)
    else:
        family_message_model.mark_read(message_id, uid)
    return jsonify({'success': True})


@content_bp.route('/api/statistics/overview')
def statistics_overview():
    if not session.get('user_id'):
        return jsonify({'success': False, 'error': '请先登录'}), 401
    uid = resolve_data_user_id()
    if not uid:
        return jsonify({
            'success': True, 'total_sessions': 0, 'total_duration': 0,
            'avg_score': 0, 'by_type': [], 'weekly_trend': [], 'recent_records': [],
        })

    stats = record_model.get_statistics(uid)
    recent = record_model.get_user_records(uid, 10)
    weekly = record_model.get_weekly_trend(uid)

    total_sessions = sum(s['total_count'] for s in stats)
    total_duration = sum(s['total_duration'] or 0 for s in stats)
    if total_sessions > 0:
        avg_score = sum((s['avg_score'] or 0) * s['total_count'] for s in stats) / total_sessions
    else:
        avg_score = 0

    return jsonify({
        'success': True,
        'total_sessions': total_sessions,
        'total_duration': total_duration,
        'avg_score': round(avg_score, 1),
        'by_type': stats,
        'weekly_trend': weekly,
        'recent_records': recent
    })


@content_bp.route('/api/statistics/dashboard')
def statistics_dashboard():
    if not session.get('user_id'):
        return jsonify({
            'success': False, 'error': '请先登录', 'records': [],
            'summary': {'total_sessions': 0, 'total_duration': 0, 'avg_score': 0, 'best_score': 0, 'active_days': 0},
            'by_type': [],
        }), 401
    scope = resolve_data_scope()
    uid = scope.get('data_user_id')
    if not uid:
        return jsonify({
            'success': True,
            'source': 'database',
            'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'scope': {'role': scope.get('role'), 'child': scope.get('child'), 'linked': False},
            'summary': {'total_sessions': 0, 'total_duration': 0, 'avg_score': 0, 'best_score': 0, 'active_days': 0},
            'by_type': [],
            'records': [],
        })

    raw_records = record_model.get_user_records(uid, 1000)
    records = []
    for row in raw_records:
        scene_type = row.get('scene_type', '')
        if scene_type == 'math':
            scene_type = 'exec'
        details = row.get('details')
        if isinstance(details, str):
            try:
                details = json.loads(details)
            except (TypeError, ValueError):
                details = {}
        created_at = row.get('created_at') or ''
        records.append({
            'id': row.get('id'),
            'date': str(created_at)[:10],
            'created_at': created_at,
            'scene_type': scene_type,
            'score': int(row.get('score') or 0),
            'duration': int(row.get('duration') or 0),
            'details': details or {},
        })

    records.sort(key=lambda record: record['created_at'])
    total_sessions = len(records)
    total_duration = sum(record['duration'] for record in records)
    avg_score = (
        sum(record['score'] for record in records) / total_sessions
        if total_sessions else 0
    )
    best_score = max((record['score'] for record in records), default=0)
    active_days = len({record['date'] for record in records if record['date']})

    by_type = {}
    for record in records:
        scene = record['scene_type']
        item = by_type.setdefault(scene, {
            'scene_type': scene,
            'total_count': 0,
            'total_duration': 0,
            'score_sum': 0,
            'best_score': 0,
        })
        item['total_count'] += 1
        item['total_duration'] += record['duration']
        item['score_sum'] += record['score']
        item['best_score'] = max(item['best_score'], record['score'])

    for item in by_type.values():
        item['avg_score'] = round(item.pop('score_sum') / item['total_count'], 1)

    return jsonify({
        'success': True,
        'source': 'database',
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'scope': {
            'role': scope.get('role'),
            'child': scope.get('child'),
            'linked': bool(uid),
        },
        'summary': {
            'total_sessions': total_sessions,
            'total_duration': total_duration,
            'avg_score': round(avg_score, 1),
            'best_score': best_score,
            'active_days': active_days,
        },
        'by_type': list(by_type.values()),
        'records': records,
    })


@content_bp.route('/api/statistics/export')
def export_report():
    if not session.get('user_id'):
        return jsonify({'success': False, 'error': '未登录'}), 401
    scope = resolve_data_scope()
    uid = scope.get('data_user_id')
    if not uid:
        return jsonify({'success': False, 'error': '所选孩子尚未绑定学生账号，暂时没有可导出的真实数据'}), 409

    user = scope.get('child') or user_model.get_user_by_id(uid) or {'child_name': '宝贝', 'child_age': 7}
    records = record_model.get_user_records(uid, 1000)
    days = request.args.get('days', 'all')
    if days in ('7', '30', '90'):
        cutoff = (datetime.now() - timedelta(days=int(days) - 1)).strftime('%Y-%m-%d')
        records = [
            record for record in records
            if str(record.get('created_at') or '')[:10] >= cutoff
        ]
    scene_filter = request.args.get('type', 'all')
    if scene_filter in ('schulte', 'anti', 'exec', 'adaptive'):
        records = [
            record for record in records
            if ('exec' if record.get('scene_type') == 'math' else record.get('scene_type')) == scene_filter
        ]

    grouped = {}
    for record in records:
        scene = record.get('scene_type') or 'exec'
        item = grouped.setdefault(scene, {
            'scene_type': scene,
            'total_count': 0,
            'avg_score': 0,
            'best_score': 0,
            'total_duration': 0,
            '_score_sum': 0,
        })
        score = int(record.get('score') or 0)
        item['total_count'] += 1
        item['_score_sum'] += score
        item['best_score'] = max(item['best_score'], score)
        item['total_duration'] += int(record.get('duration') or 0)
    for item in grouped.values():
        item['avg_score'] = item.pop('_score_sum') / item['total_count']
    stats = list(grouped.values())

    pdf = ReportGenerator.generate_training_report(user, records, stats)
    return send_file(
        pdf, as_attachment=True,
        download_name=f"training_report_{uid}.pdf",
        mimetype='application/pdf'
    )


def register_views(app):
    app.register_blueprint(content_bp)
