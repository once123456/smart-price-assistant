"""RuleScorer quality 分项：review_count 候选集内 log 相对分。"""
import os
import sys
import unittest

_VENDOR = os.path.normpath(
    os.path.join(os.path.dirname(__file__), '..', 'vendor')
)
if _VENDOR not in sys.path:
    sys.path.insert(0, _VENDOR)

from rerank.normalizer.models import NormalizedCandidate
from rerank.rule_scorer.rule_scorer import RuleScorer, _review_count_log_relative


def _cand(cid: str, review_count: int | None) -> NormalizedCandidate:
    return NormalizedCandidate(
        candidate_id=cid,
        title=cid,
        review_count=review_count,
    )


class TestReviewCountLogRelative(unittest.TestCase):
    def test_higher_review_gets_higher_relative_score(self):
        pool = [_cand('a', 50), _cand('b', 500), _cand('c', 5000)]
        rel_a = _review_count_log_relative(pool[0], pool)
        rel_b = _review_count_log_relative(pool[1], pool)
        rel_c = _review_count_log_relative(pool[2], pool)
        self.assertLess(rel_a, rel_b)
        self.assertLess(rel_b, rel_c)
        self.assertAlmostEqual(rel_c, 1.0)
        self.assertAlmostEqual(rel_a, 0.0)

    def test_single_positive_review_is_full_score(self):
        pool = [_cand('only', 120)]
        self.assertAlmostEqual(_review_count_log_relative(pool[0], pool), 1.0)

    def test_missing_or_zero_review_is_zero(self):
        pool = [_cand('a', 100), _cand('b', None), _cand('c', 0)]
        self.assertEqual(_review_count_log_relative(pool[1], pool), 0.0)
        self.assertEqual(_review_count_log_relative(pool[2], pool), 0.0)


class TestQualityScoreReviewComponent(unittest.TestCase):
    def test_review_component_uses_relative_log_not_fixed_5000(self):
        scorer = RuleScorer()
        low = NormalizedCandidate(
            candidate_id='low',
            title='low',
            rating=4.0,
            review_count=100,
        )
        high = NormalizedCandidate(
            candidate_id='high',
            title='high',
            rating=4.0,
            review_count=10000,
        )
        pool = [low, high]
        q_low = scorer._quality_score(low, pool, None)
        q_high = scorer._quality_score(high, pool, None)
        # 旧逻辑 100 与 10000 在 /5000 下都是满分 +2；新逻辑应拉开差距
        self.assertGreater(q_high, q_low)
        review_gap = q_high - q_low
        self.assertGreater(review_gap, 0.5)


if __name__ == '__main__':
    unittest.main()
