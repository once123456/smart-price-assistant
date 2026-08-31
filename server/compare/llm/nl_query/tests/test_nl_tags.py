"""NL 标签叠加与拆分单测。"""
import unittest

from compare.llm.nl_query.rules import parse_nl_filter
from compare.llm.nl_query.session import merge_tags_round, rebuild_state_from_tags, split_hard_filter_tags
from compare.llm.nl_query.tools import NlToolState


class TestNlTagsRules(unittest.TestCase):
    def test_split_hard_filter_tags(self):
        tags = split_hard_filter_tags({'maxPrice': 2000, 'color': '白色', 'storage': '256G'})
        self.assertEqual(len(tags), 3)
        labels = {t['label'] for t in tags}
        self.assertIn('2000元以下', labels)
        self.assertIn('白色', labels)
        self.assertIn('256G', labels)

    def test_mixed_query_multiple_tags(self):
        res = parse_nl_filter('2000以下 256G 白色 适合送礼')
        self.assertGreaterEqual(len(res['tags']), 4)

    def test_stack_across_rounds(self):
        first = parse_nl_filter('2000以下')
        self.assertEqual(len(first['tags']), 1)
        second = parse_nl_filter('白色', existing_tags=first['tags'])
        self.assertEqual(len(second['tags']), 2)
        labels = [t['label'] for t in second['tags']]
        self.assertIn('2000元以下', labels)
        self.assertIn('白色', labels)

    def test_same_key_replaces_tag(self):
        first = parse_nl_filter('2000以下')
        second = parse_nl_filter('3000以下', existing_tags=first['tags'])
        max_tags = [t for t in second['tags'] if 'maxPrice' in (t.get('payload') or {})]
        self.assertEqual(len(max_tags), 1)
        self.assertEqual(max_tags[0]['payload']['maxPrice'], 3000.0)


class TestNlToolState(unittest.TestCase):
    def test_merge_hard_filters_splits_tags(self):
        state = NlToolState()
        state.merge_hard_filters({'maxPrice': 2000, 'color': '白色'})
        hard = [t for t in state.tags if t['type'] == 'hard_filter']
        self.assertEqual(len(hard), 2)

    def test_append_preference_splits(self):
        state = NlToolState()
        state.append_preference({'gift': 0.8, 'lightweight': 0.7})
        soft = [t for t in state.tags if t['type'] == 'soft_preference']
        self.assertEqual(len(soft), 2)


class TestRebuildStateFromTags(unittest.TestCase):
    def test_clear_all_tags_empty_state(self):
        rebuilt = rebuild_state_from_tags([])
        self.assertEqual(rebuilt['filters'], {})
        self.assertEqual(rebuilt['supplementJson'], {})
        self.assertFalse(rebuilt['triggerRecall'])


class TestMergeTagsRound(unittest.TestCase):
    def test_replace_conflicting_price(self):
        t1 = {'id': 'a', 'label': '2000元以下', 'type': 'hard_filter', 'payload': {'maxPrice': 2000}}
        t2 = {'id': 'b', 'label': '3000元以下', 'type': 'hard_filter', 'payload': {'maxPrice': 3000}}
        out = merge_tags_round([t1], [t2])
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]['payload']['maxPrice'], 3000)
