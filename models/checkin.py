from database.db_manager import DatabaseManager
from datetime import datetime, timedelta


class CheckinModel:
    def __init__(self):
        self.db = DatabaseManager()

    def today_checkin(self, user_id, scene_type=None, score=0):
        today = datetime.now().strftime('%Y-%m-%d')
        exists = self.db.execute_query(
            "SELECT id FROM checkins WHERE user_id=? AND checkin_date=?",
            (user_id, today)
        )
        if exists:
            return False, "今天已经打卡过啦"
        rid = self.db.execute_update(
            "INSERT INTO checkins (user_id, checkin_date, scene_type, score) VALUES (?, ?, ?, ?)",
            (user_id, today, scene_type, score)
        )
        return True, rid

    def get_streak(self, user_id):
        rows = self.db.execute_query(
            "SELECT checkin_date FROM checkins WHERE user_id=? ORDER BY checkin_date DESC",
            (user_id,)
        )
        if not rows:
            return 0
        dates = [r['checkin_date'] for r in rows]
        dates.sort(reverse=True)
        streak = 0
        current = datetime.now().date()
        prev = current - timedelta(days=1)
        for i, d in enumerate(dates):
            d_obj = datetime.strptime(d, '%Y-%m-%d').date()
            if i == 0:
                if d_obj == current or d_obj == prev:
                    streak = 1
                    prev_date = d_obj - timedelta(days=1)
                    continue
                else:
                    return 0
            if d_obj == prev_date:
                streak += 1
                prev_date = d_obj - timedelta(days=1)
            else:
                break
        return streak

    def get_recent_checkins(self, user_id, days=30):
        start = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
        rows = self.db.execute_query(
            "SELECT * FROM checkins WHERE user_id=? AND checkin_date>=? ORDER BY checkin_date DESC",
            (user_id, start)
        )
        return [dict(r) for r in rows]

    def get_checkin_dates(self, user_id, month=None):
        sql = "SELECT DISTINCT checkin_date FROM checkins WHERE user_id=?"
        params = [user_id]
        if month:
            sql += " AND checkin_date LIKE ?"
            params.append(f"{month}%")
        rows = self.db.execute_query(sql, tuple(params))
        return [r['checkin_date'] for r in rows]
