# models/user.py
from database.db_manager import DatabaseManager
import hashlib


class UserModel:
    def __init__(self):
        self.db = DatabaseManager()

    def _hash_password(self, password):
        return hashlib.sha256(password.encode()).hexdigest()

    def create_user(self, username, password, child_name='宝贝', child_age=7, role='parent', child_id=None):
        """创建新用户"""
        hashed_pwd = self._hash_password(password)
        query = """
            INSERT INTO users (username, password, child_name, child_age, role, child_id)
            VALUES (?, ?, ?, ?, ?, ?)
        """
        try:
            user_id = self.db.execute_update(query, (username, hashed_pwd, child_name, child_age, role, child_id))
            return {'success': True, 'user_id': user_id}
        except Exception as e:
            return {'success': False, 'error': str(e)}

    def get_user_by_username(self, username):
        result = self.db.execute_query("SELECT * FROM users WHERE username = ?", (username,))
        return dict(result[0]) if result else None

    def verify_password(self, password, hashed_password):
        return self._hash_password(password) == hashed_password

    def link_existing_student_to_child(self, child_id, child_name, child_age, username):
        username = (username or '').strip()
        if not username:
            return {'success': False, 'error': '请填写孩子已经注册的登录账号'}
        existing = self.get_user_by_username(username)
        if not existing:
            return {'success': False, 'error': f'没有找到登录账号“{username}”，请确认孩子已注册且账号输入正确'}
        if existing.get('child_id') not in (None, '', 0, child_id):
            return {'success': False, 'error': f'账号“{username}”已经绑定了其他孩子档案'}
        if existing.get('role') == 'parent':
            owned = self.db.execute_query(
                "SELECT COUNT(*) AS count FROM children WHERE user_id=?",
                (existing['id'],),
            )
            if owned and int(owned[0]['count'] or 0) > 0:
                return {
                    'success': False,
                    'error': f'账号“{username}”是家长账号，不能作为学生账号绑定',
                }
        try:
            self.db.execute_update(
                "UPDATE users SET child_id=?, child_name=?, child_age=?, role='student' WHERE id=?",
                (child_id, child_name, int(child_age), existing['id']),
            )
            return {'success': True, 'user_id': existing['id'], 'username': username}
        except Exception as exc:
            return {'success': False, 'error': str(exc)}

    def authenticate(self, username, password):
        """用户认证"""
        hashed_pwd = self._hash_password(password)
        query = "SELECT * FROM users WHERE username = ? AND password = ?"
        result = self.db.execute_query(query, (username, hashed_pwd))
        if result:
            return dict(result[0])
        return None

    def get_user_by_id(self, user_id):
        query = "SELECT * FROM users WHERE id = ?"
        result = self.db.execute_query(query, (user_id,))
        return dict(result[0]) if result else None

    def update_child_info(self, user_id, child_name, child_age):
        query = "UPDATE users SET child_name = ?, child_age = ? WHERE id = ?"
        self.db.execute_update(query, (child_name, child_age, user_id))
