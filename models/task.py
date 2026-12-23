from database.db_manager import DatabaseManager
from datetime import datetime, timedelta


class TaskModel:
    TASK_PRESETS = [
        {'scene_type': 'schulte', 'target_count': 3, 'target_score': 70},
        {'scene_type': 'anti', 'target_count': 2, 'target_score': 65},
        {'scene_type': 'exec', 'target_count': 2, 'target_score': 65},
    ]

    def __init__(self):
        self.db = DatabaseManager()

    def ensure_today_tasks(self, user_id):
        today = datetime.now().strftime('%Y-%m-%d')
        existing = self.db.execute_query(
            "SELECT id FROM daily_tasks WHERE user_id=? AND task_date=?",
            (user_id, today)
        )
        if existing:
            return [dict(r) for r in self.db.execute_query(
                "SELECT * FROM daily_tasks WHERE user_id=? AND task_date=?", (user_id, today)
            )]
        created = []
        for preset in self.TASK_PRESETS:
            tid = self.db.execute_update(
                "INSERT INTO daily_tasks (user_id, task_date, scene_type, target_count, target_score) VALUES (?, ?, ?, ?, ?)",
                (user_id, today, preset['scene_type'], preset['target_count'], preset['target_score'])
            )
            created.append({'id': tid, **preset, 'completed_count': 0, 'status': 'pending', 'task_date': today})
        return created

    def update_progress(self, user_id, scene_type, score):
        today = datetime.now().strftime('%Y-%m-%d')
        tasks = self.db.execute_query(
            "SELECT * FROM daily_tasks WHERE user_id=? AND task_date=? AND scene_type=?",
            (user_id, today, scene_type)
        )
        updated = []
        for t in tasks:
            d = dict(t)
            new_count = d['completed_count'] + 1
            status = 'completed' if new_count >= d['target_count'] and score >= d['target_score'] else 'pending'
            self.db.execute_update(
                "UPDATE daily_tasks SET completed_count=?, status=? WHERE id=?",
                (new_count, status, d['id'])
            )
            d['completed_count'] = new_count
            d['status'] = status
            updated.append(d)
        return updated

    def get_today_progress(self, user_id):
        self.ensure_today_tasks(user_id)
        rows = self.db.execute_query(
            "SELECT * FROM daily_tasks WHERE user_id=? AND task_date=?",
            (user_id, datetime.now().strftime('%Y-%m-%d'))
        )
        return [dict(r) for r in rows]
