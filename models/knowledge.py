# models/knowledge.py
from database.db_manager import DatabaseManager


class KnowledgeModel:
    def __init__(self):
        self.db = DatabaseManager()

    def get_by_category(self, category):
        query = "SELECT * FROM knowledge_base WHERE category = ?"
        results = self.db.execute_query(query, (category,))
        return [dict(r) for r in results]

    def get_all(self):
        query = "SELECT * FROM knowledge_base ORDER BY category"
        results = self.db.execute_query(query)
        return [dict(r) for r in results]

    def search(self, keyword):
        query = "SELECT * FROM knowledge_base WHERE title LIKE ? OR content LIKE ?"
        like = f'%{keyword}%'
        results = self.db.execute_query(query, (like, like))
        return [dict(r) for r in results]