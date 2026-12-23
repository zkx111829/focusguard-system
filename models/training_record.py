# models/training_record.py
from database.db_manager import DatabaseManager
import json


class TrainingRecordModel:
    def __init__(self):
        self.db = DatabaseManager()

    def add_record(self, user_id, scene_type, score, duration, details=None):
        query = """
            INSERT INTO training_records (user_id, scene_type, score, duration, details)
            VALUES (?, ?, ?, ?, ?)
        """
        details_json = json.dumps(details) if details else None
        return self.db.execute_update(query, (user_id, scene_type, score, duration, details_json))

    def get_user_records(self, user_id, limit=50):
        query = """
            SELECT * FROM training_records 
            WHERE user_id = ? 
            ORDER BY created_at DESC 
            LIMIT ?
        """
        results = self.db.execute_query(query, (user_id, limit))
        return [dict(r) for r in results]

    def get_statistics(self, user_id):
        """获取用户统计"""
        query = """
            SELECT 
                scene_type,
                COUNT(*) as total_count,
                AVG(score) as avg_score,
                SUM(duration) as total_duration,
                MAX(score) as best_score
            FROM training_records 
            WHERE user_id = ?
            GROUP BY scene_type
        """
        results = self.db.execute_query(query, (user_id,))
        return [dict(r) for r in results]

    def get_weekly_trend(self, user_id):
        """获取最近7天趋势"""
        query = """
            SELECT 
                DATE(created_at) as date,
                COUNT(*) as count,
                AVG(score) as avg_score
            FROM training_records 
            WHERE user_id = ? AND created_at >= DATE('now', '-7 days')
            GROUP BY DATE(created_at)
            ORDER BY date
        """
        results = self.db.execute_query(query, (user_id,))
        return [dict(r) for r in results]