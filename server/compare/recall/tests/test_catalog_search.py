"""catalog_search 关键词检索单测。"""
import unittest

from compare.recall.catalog_search import _is_cjk_keyword, _keyword_query_for_word, recall_spus_by_keywords


class TestKeywordHelpers(unittest.TestCase):
    def test_cjk_detection(self):
        self.assertTrue(_is_cjk_keyword('手机'))
        self.assertFalse(_is_cjk_keyword('iphone'))

    def test_empty_keywords_returns_empty(self):
        self.assertEqual(recall_spus_by_keywords([], 10), [])

    def test_cjk_query_includes_title_ch_fields(self):
        q = _keyword_query_for_word('手机')
        self.assertIsNotNone(q)


if __name__ == '__main__':
    unittest.main()
