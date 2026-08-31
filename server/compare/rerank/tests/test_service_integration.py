"""Django + rec 端到端重排（需 Python 3.10+ 与 pydantic）。"""
import os
import sys
import unittest

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smart_price.settings')
django.setup()

from compare.rerank.service import _rec_runtime_ok, rerank_product_items


@unittest.skipUnless(sys.version_info >= (3, 10), 'rec requires Python 3.10+')
class TestRecServiceIntegration(unittest.TestCase):
    def test_rerank_product_items(self):
        if not _rec_runtime_ok():
            self.skipTest('rec runtime not available')

        items = [
            {
                'id': 'jd-1',
                'title': 'Apple iPhone 15 Pro Max 256GB 原色钛金属',
                'brand': 'Apple',
                'categoryL2': '手机/智能手机',
                'price': 8799.0,
                'rating': 4.9,
                'sales': 1000,
                'shopType': '京东自营',
                'tags': ['自营'],
            },
            {
                'id': 'jd-2',
                'title': 'Apple iPhone 15 Pro Max 256GB 蓝色钛金属',
                'brand': 'Apple',
                'categoryL2': '手机/智能手机',
                'price': 8699.0,
                'rating': 4.8,
                'sales': 800,
                'shopType': '第三方',
                'tags': [],
            },
        ]
        query_item = {
            'title': 'Apple iPhone 15 Pro Max',
            'category': '手机/智能手机',
            'brand': 'Apple',
            'skuPvs': {'storage': '256GB', 'color': '原色钛金属'},
        }
        attributes = {
            'brand': 'Apple',
            'model': 'iPhone 15 Pro Max',
            'storage': '256GB',
            'color': '原色钛金属',
            'categoryL2': '手机/智能手机',
        }
        ordered, meta = rerank_product_items(
            items,
            query_item=query_item,
            attributes=attributes,
            task_id='integration-test',
        )
        self.assertIsNotNone(meta)
        self.assertEqual(meta.get('rerankProvider'), 'rec_v0.2.2')
        self.assertEqual(len(ordered), 2)
        self.assertEqual({x['id'] for x in ordered}, {'jd-1', 'jd-2'})


if __name__ == '__main__':
    unittest.main()
