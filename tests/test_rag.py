import unittest

from src.rag import documents, search


class RetrievalTest(unittest.TestCase):
    def test_bilingual(self):
        for query, expected in [('怎么做俯卧撑', 'Pushups'), ('how to do push-ups', 'Pushups'),
                                ('哑铃卧推', 'Dumbbell_Bench_Press'), ('平板支撑', 'Plank')]:
            self.assertEqual(search(query)[0]['id'], expected)

    def test_filters(self):
        rows = search('新手徒手练胸')
        self.assertTrue(rows)
        for row in rows:
            self.assertTrue({'beginner', 'body only', 'chest', 'strength'} <= set(row['tags']))

    def test_grounding(self):
        self.assertEqual(search('今日天气'), [])
        for row in documents():
            self.assertTrue(row['source'] and row['text_en'])
