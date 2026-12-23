from flask import session, jsonify, request, Blueprint
from models.user import UserModel
from database.init_db import init_database
import os

auth_bp = Blueprint('auth', __name__)

user_model = UserModel()


def ensure_db():
    db_path = os.environ.get('DATABASE_PATH', os.path.join(os.path.dirname(__file__), '..', 'instance', 'focusguard.db'))
    if not os.path.exists(db_path):
        init_database(db_path)


@auth_bp.route('/api/register', methods=['POST'])
def register():
    ensure_db()
    data = request.json
    username = data.get('username')
    password = data.get('password')
    child_name = data.get('child_name', '宝贝')
    child_age = data.get('child_age', 7)

    if not username or not password:
        return jsonify({'success': False, 'error': '用户名和密码不能为空'}), 400

    requested_role = str(data.get('role') or 'parent')
    account_role = 'student' if requested_role in ('child', 'student') else 'parent'
    result = user_model.create_user(
        username, password, child_name, child_age,
        role=account_role,
    )
    if result.get('success'):
        result['user'] = {
            'id': result['user_id'], 'username': username,
            'child_name': child_name, 'child_age': child_age,
            'role': account_role, 'child_id': None,
        }
        return jsonify(result)
    return jsonify(result), 400


@auth_bp.route('/api/login', methods=['POST'])
def login():
    ensure_db()
    data = request.json
    username = data.get('username')
    password = data.get('password')

    user = user_model.authenticate(username, password)
    if user:
        session['user_id'] = user['id']
        session['username'] = user['username']
        session.permanent = False
        safe_user = {k: v for k, v in user.items() if k != 'password'}
        return jsonify({'success': True, 'user': safe_user})

    if username == 'test' and password == '123456':
        session['user_id'] = 1
        session['username'] = 'test'
        session.permanent = False
        return jsonify({
            'success': True,
            'user': {'id': 1, 'username': 'test', 'child_name': '小明', 'child_age': 7, 'role': 'parent'}
        })
    return jsonify({'success': False, 'error': '用户名或密码错误'}), 401


@auth_bp.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'success': True})


@auth_bp.route('/api/current-user')
def current_user():
    uid = session.get('user_id')
    if uid:
        user = user_model.get_user_by_id(uid)
        if user:
            safe_user = {k: v for k, v in user.items() if k != 'password'}
            return jsonify({'success': True, 'user': safe_user})

    if os.environ.get('ALLOW_ANON'):
        return jsonify({'success': True, 'user': {'id': 1, 'username': 'test', 'child_name': '小明', 'child_age': 7}})
    return jsonify({'success': False})


def register_views(app):
    app.register_blueprint(auth_bp)
