from database.db_manager import DatabaseManager


class ChildrenModel:
    def __init__(self):
        self.db = DatabaseManager()

    def list(self, user_id):
        rows = self.db.execute_query("""
            SELECT c.*, u.id AS student_user_id, u.username AS student_username
            FROM children c
            LEFT JOIN users u ON u.child_id = c.id AND u.role = 'student'
            WHERE c.user_id = ?
            ORDER BY c.id
        """, (user_id,))
        return [dict(r) for r in rows]

    def get(self, child_id, user_id):
        rows = self.db.execute_query("""
            SELECT c.*, u.id AS student_user_id, u.username AS student_username
            FROM children c
            LEFT JOIN users u ON u.child_id = c.id AND u.role = 'student'
            WHERE c.id = ? AND c.user_id = ?
        """, (child_id, user_id))
        return dict(rows[0]) if rows else None

    def create(self, user_id, name, age=7, gender='男', grade=None, hobbies=None, notes=None):
        return self.db.execute_update(
            "INSERT INTO children (user_id, name, age, gender, grade, hobbies, notes) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, name, age, gender, grade, hobbies, notes)
        )

    def update(self, child_id, user_id, **kwargs):
        cols = []
        vals = []
        for k, v in kwargs.items():
            if v is not None:
                cols.append(f"{k}=?")
                vals.append(v)
        if not cols:
            return False
        vals.append(child_id)
        vals.append(user_id)
        self.db.execute_update(f"UPDATE children SET {','.join(cols)} WHERE id=? AND user_id=?", tuple(vals))
        return True

    def delete(self, child_id, user_id):
        self.db.execute_update("DELETE FROM children WHERE id=? AND user_id=?", (child_id, user_id))
