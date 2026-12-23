from database.db_manager import DatabaseManager


class FamilyGoalModel:
    def __init__(self):
        self.db = DatabaseManager()
        self._ensure_table()

    def _ensure_table(self):
        self.db.execute_update(
            """
            CREATE TABLE IF NOT EXISTS family_goals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                child_id INTEGER,
                title TEXT NOT NULL,
                target_sessions INTEGER DEFAULT 5,
                target_average INTEGER DEFAULT 70,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                reward TEXT,
                notes TEXT,
                status TEXT DEFAULT 'active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

    def create(self, user_id, title, target_sessions, target_average,
               start_date, end_date, reward='', notes='', child_id=None):
        self.db.execute_update(
            "UPDATE family_goals SET status='archived' WHERE user_id=? AND status='active'",
            (user_id,),
        )
        return self.db.execute_update(
            """
            INSERT INTO family_goals (
                user_id, child_id, title, target_sessions, target_average,
                start_date, end_date, reward, notes, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
            """,
            (
                user_id, child_id, title, target_sessions, target_average,
                start_date, end_date, reward, notes,
            ),
        )

    def list(self, user_id, limit=100):
        rows = self.db.execute_query(
            """
            SELECT * FROM family_goals
            WHERE user_id=?
            ORDER BY CASE status WHEN 'active' THEN 0 ELSE 1 END, created_at DESC
            LIMIT ?
            """,
            (user_id, limit),
        )
        return [dict(row) for row in rows]

    def archive(self, goal_id, user_id):
        return self.db.execute_update(
            "UPDATE family_goals SET status='archived' WHERE id=? AND user_id=?",
            (goal_id, user_id),
        )

    def delete(self, goal_id, user_id):
        return self.db.execute_update(
            "DELETE FROM family_goals WHERE id=? AND user_id=?",
            (goal_id, user_id),
        )
