"""首页推荐榜单召回单测。"""
from django.test import TestCase

from compare.home.personalized import fetch_personalized_rank, recall_candidates_for_history
from compare.models import ProductSKU, ProductSPU


class TestPersonalizedRank(TestCase):
    def setUp(self):
        self.spu = ProductSPU.objects.create(
            spu_id='home_rank_test',
            title='Sony WH-1000XM5 Headphones',
            title_ch='索尼降噪耳机',
            brand='Sony',
            category_l1='Electronics',
            category_l2='Headphones',
            image_url='https://example.com/img.jpg',
        )
        ProductSKU.objects.create(
            spu=self.spu,
            shop_name='Sony Store',
            price=2199.0,
            platform='shopify',
        )

    def test_recall_from_spu_by_brand(self):
        history = [{'attributes': {'brand': 'Sony', 'categoryL2': '耳机'}}]
        items = recall_candidates_for_history(history, limit=10)
        self.assertGreaterEqual(len(items), 1)
        self.assertIn('Sony', items[0]['title'])

    def test_cold_start_returns_catalog_items(self):
        res = fetch_personalized_rank({'history': [], 'historyCount': 0, 'limit': 6})
        self.assertGreaterEqual(len(res['items']), 1)
        self.assertFalse(res['basedOnHistory'])
