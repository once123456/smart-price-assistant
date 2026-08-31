"""多路召回单测。"""
import unittest
from unittest.mock import patch

from compare.recall.multi_path import PATH_WEIGHTS, _should_multi_path, recall_with_multi_path
from compare.recall.engine import RecallHit


class TestShouldMultiPath(unittest.TestCase):
    def test_empty_supplement_no_trigger(self):
        self.assertFalse(_should_multi_path({}, trigger_recall=False))

    def test_trigger_recall_true(self):
        self.assertTrue(_should_multi_path({}, trigger_recall=True))


class TestHotFallbackDisabled(unittest.TestCase):
    def test_no_hot_fallback_by_default(self):
        hit = RecallHit(spu=object(), skus=[], recall_score=1.0, recall_source='vector')
        with patch('compare.recall.multi_path._should_multi_path', return_value=True):
            with patch('compare.recall.multi_path._collect_keywords', return_value=[]):
                with patch('compare.recall.multi_path._collect_categories', return_value=[]):
                    with patch('compare.recall.multi_path.fuse_recall_paths', return_value=[hit]):
                        fused, label = recall_with_multi_path(
                            [hit],
                            supplement={'preferences': {'gift': 0.8}},
                            anchor_category='手机',
                            trigger_recall=True,
                        )
        self.assertEqual(len(fused), 1)
        self.assertNotIn('hot_fallback', PATH_WEIGHTS)


if __name__ == '__main__':
    unittest.main()
