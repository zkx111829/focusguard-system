from flask import request, session

from models.children import ChildrenModel
from models.user import UserModel


children_model = ChildrenModel()
user_model = UserModel()


def resolve_data_scope():
    uid = session.get('user_id')
    if not uid:
        return {'user': None, 'data_user_id': None, 'child': None, 'children': [], 'role': None}

    user = user_model.get_user_by_id(uid)
    if not user:
        return {'user': None, 'data_user_id': None, 'child': None, 'children': [], 'role': None}

    role = user.get('role') or 'parent'
    if role == 'student':
        return {
            'user': user,
            'data_user_id': uid,
            'child': {'id': user.get('child_id'), 'name': user.get('child_name'), 'age': user.get('child_age')},
            'children': [],
            'role': role,
        }

    children = children_model.list(uid)
    if not children:
        return {'user': user, 'data_user_id': uid, 'child': None, 'children': [], 'role': role}

    payload = request.get_json(silent=True) or {}
    requested = request.args.get('child_id') or payload.get('child_id') or session.get('active_child_id')
    selected = next((child for child in children if str(child['id']) == str(requested)), None)
    if selected is None:
        selected = children[0]
    session['active_child_id'] = selected['id']
    return {
        'user': user,
        'data_user_id': selected.get('student_user_id'),
        'child': selected,
        'children': children,
        'role': role,
    }


def resolve_data_user_id():
    return resolve_data_scope().get('data_user_id')
