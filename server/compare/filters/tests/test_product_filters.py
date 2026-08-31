"""ProductFilters 单测；与 client mocks 关键字段行为对齐（服务端为权威实现）。"""
import unittest

from compare.filters.product_filters import (
    apply_product_filters,
    client_filters_to_rec,
    extract_adapter_meta,
    merge_filter_keywords_into_structured,
    supplement_to_rec_preferences,
)
from compare.rerank.preference_boost import apply_preference_boost
from compare.providers.recommend_ranker import RuleRecommendRanker
from compare.llm.nl_query.rules import parse_nl_filter


def _mock_recommend_score(item: dict) -> float:
    """与 client/src/mocks/products.ts recommendScore 一致。"""
    rating = float(item.get('rating') or 0)
    sales = float(item.get('sales') or 0)
    price = float(item.get('price') or 0)
    return rating * 0.4 + sales * 0.00001 - price * 0.001


class TestProductFilters(unittest.TestCase):
    def test_min_rating_and_exclude_brands(self):
        items = [
            {'id': '1', 'title': '耐克鞋', 'brand': '耐克', 'price': 100, 'rating': 4.8},
            {'id': '2', 'title': '杂牌鞋', 'brand': '杂牌', 'price': 50, 'rating': 3.0},
            {'id': '3', 'title': '阿迪', 'brand': '阿迪', 'price': 80, 'rating': 4.6},
        ]
        out = apply_product_filters(
            items,
            {'minRating': 4.5, 'excludeBrands': ['杂牌']},
        )
        self.assertEqual([x['id'] for x in out], ['1', '3'])

    def test_brand_and_storage_filters(self):
        items = [
            {'id': '1', 'title': '华为 Mate 60 256G', 'brand': '华为', 'price': 5000},
            {'id': '2', 'title': '小米 14 128G', 'brand': '小米', 'price': 3000},
        ]
        out = apply_product_filters(items, {'brand': '华为', 'storage': '256G'})
        self.assertEqual([x['id'] for x in out], ['1'])

    def test_keyword_color_shop(self):
        items = [
            {'id': '1', 'title': '白色运动鞋', 'shopType': '京东自营', 'price': 100},
            {'id': '2', 'title': '黑色包', 'shopType': '第三方', 'price': 50},
        ]
        out = apply_product_filters(
            items,
            {'color': '白', 'shop': '自营', 'keyword': '运动'},
        )
        self.assertEqual([x['id'] for x in out], ['1'])

    def test_client_filters_to_rec_no_adapter_keys(self):
        rec = client_filters_to_rec(
            {'minPrice': 1, 'minRating': 5, 'excludeBrands': ['X']},
        )
        self.assertIn('min_price', rec)
        self.assertNotIn('_min_rating', rec)
        self.assertNotIn('seller_exclude', rec)

    def test_extract_adapter_meta(self):
        meta = extract_adapter_meta(
            {
                'minPrice': 100,
                'maxPrice': 500,
                'shop': '自营',
                'minRating': 4.5,
                'excludeBrands': ['杂牌'],
                'keyword': '女',
            },
        )
        self.assertEqual(meta['min_price'], 100.0)
        self.assertEqual(meta['max_price'], 500.0)
        self.assertEqual(meta['shop'], '自营')
        self.assertEqual(meta['min_rating'], 4.5)
        self.assertEqual(meta['exclude_brands'], ['杂牌'])
        self.assertEqual(meta['keyword'], '女')

    def test_apply_adapter_post_filters_can_filter_price(self):
        items = [
            {'id': '1', 'title': 'A', 'price': 1000, 'shopType': '京东自营', 'tags': []},
            {'id': '2', 'title': 'B', 'price': 10, 'shopType': '第三方', 'tags': []},
            {'id': '3', 'title': 'C', 'price': 1, 'shopType': '京东自营', 'tags': []},
        ]
        # 模拟 rec 侧过滤未能体现在最终扁平化输出时，adapter 兜底过滤必须生效。
        from compare.filters.product_filters import apply_adapter_post_filters

        out = apply_adapter_post_filters(
            items,
            {'max_price': 1},
        )
        self.assertEqual([x['id'] for x in out], ['3'])

    def test_merge_keyword_into_structured_not_raw_text(self):
        structured = merge_filter_keywords_into_structured(
            {'brand': 'Nike'},
            {'keyword': '跑鞋', 'color': '白'},
        )
        self.assertEqual(structured['search_keyword'], '跑鞋')
        self.assertEqual(structured['color'], '白')

    def test_is_self_operated_filter(self):
        items = [
            {'id': '1', 'title': 'A', 'shopType': '京东自营', 'tags': [], 'price': 1},
            {'id': '2', 'title': 'B', 'shopType': '第三方', 'tags': [], 'price': 1},
        ]
        out = apply_product_filters(items, {'isSelfOperated': True})
        self.assertEqual([x['id'] for x in out], ['1'])

    def test_supplement_to_rec_preferences_maps_value_for_money(self):
        out = supplement_to_rec_preferences({'preferences': {'value_for_money': 0.7}})
        self.assertTrue(out.get('prefer_low_price'))
        self.assertTrue(out.get('prefer_high_rating'))

    def test_preference_boost_skips_vendor_mapped_keys(self):
        items = [
            {'id': '1', 'title': '礼盒套装', 'price': 100, 'rating': 4.9},
            {'id': '2', 'title': '普通商品', 'price': 100, 'rating': 4.0},
        ]
        boosted = apply_preference_boost(items, {'gift': 0.9})
        self.assertEqual([x['id'] for x in boosted], ['1', '2'])

    def test_preference_boost_lightweight_reorders(self):
        items = [
            {'id': '1', 'title': '厚重游戏本', 'price': 100},
            {'id': '2', 'title': '轻薄笔记本', 'price': 100},
        ]
        boosted = apply_preference_boost(items, {'lightweight': 0.8})
        self.assertEqual(boosted[0]['id'], '2')

    def test_gender_keyword_like_mock(self):
        items = [
            {'id': '1', 'title': '女士运动鞋', 'price': 1},
            {'id': '2', 'title': '男士背包', 'price': 1},
        ]
        out = apply_product_filters(items, {'keyword': '女'})
        self.assertEqual([x['id'] for x in out], ['1'])


class TestMockParityContracts(unittest.TestCase):
    """与 client mocks 可对照的契约（非逐字相同，关键字段一致）。"""

    def test_nl_rules_price_range_like_mock(self):
        """mock/llmFilter: 「2000以内」类 → maxPrice；规则 stub 用「低于」。"""
        parsed = parse_nl_filter('低于2000')
        self.assertEqual(parsed['filters'].get('maxPrice'), 2000.0)

    def test_nl_rules_self_operated(self):
        parsed = parse_nl_filter('京东自营')
        self.assertEqual(parsed['filters'].get('shop'), '自营')

    def test_nl_rules_yuan_and_inner_like_mock(self):
        parsed = parse_nl_filter('2000元以内')
        self.assertEqual(parsed['filters'].get('maxPrice'), 2000.0)

    def test_nl_rules_exclude_brands_like_mock(self):
        parsed = parse_nl_filter('不要杂牌')
        self.assertIn('杂牌', parsed['filters'].get('excludeBrands', []))

    def test_nl_rules_gender_keyword(self):
        parsed = parse_nl_filter('女生款')
        self.assertEqual(parsed['filters'].get('keyword'), '女')

    def test_rule_recommend_ranker_matches_mock_formula(self):
        items = [
            {'id': 'a', 'rating': 4.5, 'sales': 10000, 'price': 500},
            {'id': 'b', 'rating': 4.5, 'sales': 10000, 'price': 600},
        ]
        ranked = RuleRecommendRanker().rerank(items, {})
        scores = {it['id']: _mock_recommend_score(it) for it in items}
        self.assertEqual(ranked[0]['id'], max(scores, key=scores.get))


if __name__ == '__main__':
    unittest.main()
