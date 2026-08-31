"""rec adapter 映射与扁平化单测。"""
import os
import sys
import unittest

# Django 未 setup 时仅测纯 mapper
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from compare.rerank.mapper import (
    apply_flat_order,
    build_rerank_request,
    client_filters_to_rec,
    flatten_block_candidate_ids,
    product_item_to_candidate,
)


class TestMapper(unittest.TestCase):
    def test_client_filters_to_rec(self):
        out = client_filters_to_rec({'minPrice': 100, 'maxPrice': 500, 'shop': '自营'})
        self.assertEqual(out['min_price'], 100.0)
        self.assertEqual(out['max_price'], 500.0)
        self.assertEqual(out['seller_include'], ['自营'])

    def test_product_item_to_candidate(self):
        cand = product_item_to_candidate(
            {
                'id': 'jd-1',
                'title': 'Test Phone',
                'brand': 'Apple',
                'categoryL2': '手机',
                'price': 999.0,
                'rating': 4.5,
                'sales': 100,
                'shopType': '京东自营',
                'tags': ['自营'],
            },
            0,
        )
        self.assertEqual(cand['candidate_id'], 'jd-1')
        self.assertEqual(cand['offers'][0]['final_price'], 999.0)
        self.assertTrue(cand['quality']['is_self_operated'])

    def test_product_item_multi_offers(self):
        cand = product_item_to_candidate(
            {
                'id': 'jd-10',
                'title': 'Multi Offer Phone',
                'price': 100.0,
                'shopType': '京东自营',
                'recallScore': 0.88,
                'spuId': 'train_0',
                'offers': [
                    {'offerId': 'jd-10', 'shopName': '京东自营', 'price': 100.0},
                    {'offerId': 'jd-11', 'shopName': '淘宝旗舰店', 'price': 105.0},
                    {'offerId': 'synth-train_0-2', 'shopName': '苏宁易购', 'price': 98.0},
                ],
            },
            0,
        )
        self.assertEqual(len(cand['offers']), 3)
        self.assertEqual(cand['recall_score'], 0.88)
        prices = sorted(o['final_price'] for o in cand['offers'])
        self.assertEqual(prices, [98.0, 100.0, 105.0])

    def test_build_rerank_request(self):
        req = build_rerank_request(
            [{'id': 'jd-1', 'title': 'A', 'price': 1}],
            query_item={'title': 'Apple', 'category': '手机', 'brand': 'Apple'},
            attributes={'model': 'iPhone', 'storage': '256GB'},
            filters={'maxPrice': 9000},
            task_id='task-1',
            top_k=10,
        )
        self.assertEqual(req['request_id'], 'rrk_task-1')
        self.assertEqual(len(req['candidates']), 1)
        self.assertEqual(req['query']['structured_attrs']['brand'], 'Apple')
        self.assertEqual(req['query']['filters']['max_price'], 9000.0)

    def test_build_rerank_request_keyword_not_raw_text(self):
        req = build_rerank_request(
            [{'id': 'jd-1', 'title': 'A', 'price': 1}],
            query_item={'title': 'Apple iPhone 自营'},
            filters={'keyword': '耐克', 'color': '白', 'minRating': 4.5},
            task_id='t1',
        )
        self.assertNotIn('raw_text', req['query'])
        self.assertNotIn('ocr_text', req['query'])
        self.assertEqual(req['query']['structured_attrs'].get('title'), 'Apple iPhone 自营')
        self.assertEqual(req['query']['structured_attrs'].get('search_keyword'), '耐克')
        self.assertEqual(req['query']['structured_attrs'].get('color'), '白')
        self.assertEqual(req['_adapter_meta'].get('min_rating'), 4.5)

    def test_flatten_blocks(self):
        blocks = {
            'exact_match_cluster': {'candidate_id': 'a'},
            'price_compare_offers': [{'candidate_id': 'b'}],
            'similar_products': [{'candidate_id': 'c'}],
            'alternatives': [{'candidate_id': 'd'}],
        }
        ids = flatten_block_candidate_ids(blocks)
        self.assertEqual(ids, ['a', 'b', 'c', 'd'])

    def test_apply_flat_order(self):
        items = [
            {'id': 'b', 'title': 'B'},
            {'id': 'a', 'title': 'A'},
            {'id': 'c', 'title': 'C'},
        ]
        ordered = apply_flat_order(items, ['a', 'c'])
        self.assertEqual([x['id'] for x in ordered], ['a', 'c', 'b'])


if __name__ == '__main__':
    unittest.main()
