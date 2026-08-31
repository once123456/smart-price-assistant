"""关键词召回曝光加权单测。"""
import unittest

from compare.providers.recommend_ranker import RuleRecommendRanker
from compare.rerank.recall_source_boost import (
    apply_recall_exposure_to_items,
    exposure_score_bonus,
    is_keyword_recall_source,
)


class TestRecallSourceBoost(unittest.TestCase):
    def test_keyword_source_detection(self):
        self.assertTrue(is_keyword_recall_source('category_rules'))
        self.assertFalse(is_keyword_recall_source('vector'))

    def test_boost_inflates_recall_score(self):
        item = {'recallSource': 'category_rules', 'recallScore': 0.1}
        out = apply_recall_exposure_to_items([item])[0]
        self.assertGreater(out['recallScore'], 0.1)
        self.assertLessEqual(out['recallScore'], 1.0)

    def test_rule_ranker_prefers_keyword_recall(self):
        vec = {
            'id': 'a',
            'rating': 4.5,
            'sales': 1000,
            'price': 100,
            'recallSource': 'vector',
            'recallScore': 0.9,
        }
        kw = {
            'id': 'b',
            'rating': 3.0,
            'sales': 10,
            'price': 100,
            'recallSource': 'category_rules',
            'recallScore': 0.2,
        }
        ranked = RuleRecommendRanker().rerank([vec, kw], {})
        self.assertEqual(ranked[0]['id'], 'b')

    def test_exposure_bonus_values(self):
        self.assertGreater(exposure_score_bonus('keyword'), exposure_score_bonus('vector'))


if __name__ == '__main__':
    unittest.main()
