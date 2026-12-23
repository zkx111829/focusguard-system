# models/message.py
from database.db_manager import DatabaseManager
from datetime import datetime


class MessageModel:
    def __init__(self):
        self.db = DatabaseManager()

    def send_message(self, user_id, content):
        query = "INSERT INTO messages (user_id, content, status) VALUES (?, ?, 'pending')"
        return self.db.execute_update(query, (user_id, content))

    def get_user_messages(self, user_id):
        query = """
            SELECT * FROM messages 
            WHERE user_id = ? 
            ORDER BY created_at DESC
        """
        results = self.db.execute_query(query, (user_id,))
        return [dict(r) for r in results]

    def reply_message(self, message_id, reply):
        query = """
            UPDATE messages 
            SET reply = ?, status = 'replied', replied_at = ?
            WHERE id = ?
        """
        self.db.execute_update(query, (reply, datetime.now(), message_id))

    def get_pending_count(self):
        query = "SELECT COUNT(*) as count FROM messages WHERE status = 'pending'"
        result = self.db.execute_query(query)
        return result[0]['count'] if result else 0