import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ParentKnowledgeTests(unittest.TestCase):
    def test_knowledge_data_is_complete_and_valid(self):
        data = json.loads(
            (ROOT / 'static' / 'data' / 'parent_knowledge.json').read_text(encoding='utf-8')
        )
        articles = data['articles']
        self.assertGreaterEqual(len(articles), 20)
        self.assertGreaterEqual(
            sum(len(article['quiz']) for article in articles),
            50,
        )
        self.assertEqual(len({article['id'] for article in articles}), len(articles))
        self.assertEqual(
            {article['category'] for article in articles},
            set(data['categories']),
        )
        for article in articles:
            self.assertTrue(article['sections'])
            self.assertTrue(article['quiz'])
            for question in article['quiz']:
                self.assertTrue(0 <= question['answer'] < len(question['options']))

    def test_knowledge_page_has_advanced_learning_features(self):
        html = (ROOT / 'templates' / 'knowledge.html').read_text(encoding='utf-8')
        for marker in (
            'searchInput',
            'articleFilter',
            'focusguard_knowledge_bookmarks_v2',
            'focusguard_knowledge_progress_v2',
            'startQuizBtn',
            'quizAverage',
            'parent_knowledge.json',
        ):
            self.assertIn(marker, html)
        self.assertNotIn('picsum.photos', html)

    def test_every_article_has_practical_expansion_content(self):
        articles = json.loads(
            (ROOT / 'static' / 'data' / 'parent_knowledge.json').read_text(encoding='utf-8')
        )['articles']
        expansions = json.loads(
            (ROOT / 'static' / 'data' / 'parent_knowledge_expansions.json').read_text(encoding='utf-8')
        )['expansions']
        self.assertEqual({article['id'] for article in articles}, set(expansions))
        for expansion in expansions.values():
            self.assertGreaterEqual(len(expansion['actions']), 3)
            self.assertGreaterEqual(len(expansion['avoid']), 3)
            self.assertTrue(expansion['scenario'])
            self.assertTrue(expansion['help'])


if __name__ == '__main__':
    unittest.main()
