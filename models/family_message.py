from database.db_manager import DatabaseManager
from datetime import datetime


class FamilyMessageModel:
    def __init__(self):
        self.db = DatabaseManager()
        self._ensure_table()

    def _ensure_table(self):
        self.db.execute_update(
            """
            CREATE TABLE IF NOT EXISTS family_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                child_id INTEGER,
                message_type TEXT DEFAULT 'encouragement',
                content TEXT NOT NULL,
                deliver_date TEXT NOT NULL,
                status TEXT DEFAULT 'unread',
                read_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

    def create(self, user_id, content, message_type='encouragement',
               deliver_date=None, child_id=None):
        deliver_date = deliver_date or datetime.now().strftime('%Y-%m-%d')
        return self.db.execute_update(
            """
            INSERT INTO family_messages (
                user_id, child_id, message_type, content, deliver_date, status
            ) VALUES (?, ?, ?, ?, ?, 'unread')
            """,
            (user_id, child_id, message_type, content, deliver_date),
        )

    def list(self, user_id, limit=100):
        rows = self.db.execute_query(
            """
            SELECT * FROM family_messages
            WHERE user_id=?
            ORDER BY deliver_date DESC, created_at DESC
            LIMIT ?
            """,
            (user_id, limit),
        )
        return [dict(row) for row in rows]

    def latest(self, user_id):
        rows = self.db.execute_query(
            """
            SELECT * FROM family_messages
            WHERE user_id=? AND deliver_date<=?
            ORDER BY status='unread' DESC, deliver_date DESC, created_at DESC
            LIMIT 1
            """,
            (user_id, datetime.now().strftime('%Y-%m-%d')),
        )
        return dict(rows[0]) if rows else None

    def mark_read(self, message_id, user_id):
        return self.db.execute_update(
            """
            UPDATE family_messages
            SET status='read', read_at=?
            WHERE id=? AND user_id=?
            """,
            (datetime.now(), message_id, user_id),
        )

    def delete(self, message_id, user_id):
        return self.db.execute_update(
            "DELETE FROM family_messages WHERE id=? AND user_id=?",
            (message_id, user_id),
        )
