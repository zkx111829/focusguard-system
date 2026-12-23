from database.db_manager import DatabaseManager


class ObservationModel:
    def __init__(self):
        self.db = DatabaseManager()
        self._ensure_table()

    def _ensure_table(self):
        self.db.execute_update(
            """
            CREATE TABLE IF NOT EXISTS parent_observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                child_id INTEGER,
                observation_date TEXT NOT NULL,
                behavior_type TEXT NOT NULL,
                severity INTEGER DEFAULT 3,
                duration_minutes INTEGER DEFAULT 0,
                trigger_context TEXT,
                parent_response TEXT,
                outcome TEXT DEFAULT 'same',
                note TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

    def create(self, user_id, observation_date, behavior_type, severity=3,
               duration_minutes=0, trigger_context='', parent_response='',
               outcome='same', note='', child_id=None):
        return self.db.execute_update(
            """
            INSERT INTO parent_observations (
                user_id, child_id, observation_date, behavior_type, severity,
                duration_minutes, trigger_context, parent_response, outcome, note
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id, child_id, observation_date, behavior_type, severity,
                duration_minutes, trigger_context, parent_response, outcome, note,
            ),
        )

    def list(self, user_id, limit=200):
        rows = self.db.execute_query(
            """
            SELECT * FROM parent_observations
            WHERE user_id = ?
            ORDER BY observation_date DESC, created_at DESC
            LIMIT ?
            """,
            (user_id, limit),
        )
        return [dict(row) for row in rows]

    def delete(self, observation_id, user_id):
        return self.db.execute_update(
            "DELETE FROM parent_observations WHERE id=? AND user_id=?",
            (observation_id, user_id),
        )
