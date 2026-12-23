from database.db_manager import DatabaseManager
from datetime import datetime, timedelta


class AchievementModel:
    def __init__(self):
        self.db = DatabaseManager()

    def get_all_achievements(self):
        results = self.db.execute_query("SELECT * FROM achievements ORDER BY points")
        return [dict(r) for r in results]

    def get_user_achievements(self, user_id):
        sql = """
        SELECT a.*, ua.unlocked_at
        FROM achievements a
        LEFT JOIN user_achievements ua ON a.code = ua.achievement_code AND ua.user_id = ?
        ORDER BY a.points
        """
        results = self.db.execute_query(sql, (user_id,))
        return [dict(r) for r in results]

    def check_and_unlock(self, user_id, condition_type, current_value):
        sql = "SELECT * FROM achievements WHERE condition_type = ? AND condition_value <= ?"
        candidates = self.db.execute_query(sql, (condition_type, current_value))
        newly = []
        for ach in candidates:
            a = dict(ach)
            exists = self.db.execute_query(
                "SELECT id FROM user_achievements WHERE user_id=? AND achievement_code=?",
                (user_id, a['code'])
            )
            if not exists:
                self.db.execute_update(
                    "INSERT INTO user_achievements (user_id, achievement_code) VALUES (?, ?)",
                    (user_id, a['code'])
                )
                newly.append(a)
        return newly

    def get_total_points(self, user_id):
        sql = """
        SELECT COALESCE(SUM(a.points), 0) as total
        FROM user_achievements ua
        JOIN achievements a ON ua.achievement_code = a.code
        WHERE ua.user_id = ?
        """
        row = self.db.execute_query(sql, (user_id,))
        return row[0]['total'] if row else 0
