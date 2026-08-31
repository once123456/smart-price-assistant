"""SPU/SKU 映射与双表召回联查单测。"""
from django.test import TestCase

from compare.models import ProductSKU, ProductSPU
from compare.recall.engine import RecallHit, _load_spu_hits
from compare.recall.mapper import (
    resolve_shop_type,
    spu_skus_to_flat_product_items,
    spu_skus_to_product_items,
)


class TestSpuSkuMapper(TestCase):
    def setUp(self):
        self.spu = ProductSPU.objects.create(
            spu_id='train_test_0',
            title='Test Widget',
            description='A fine widget',
            category_l1='Electronics',
            category_l2='Gadgets',
            brand='Acme',
            image_url='https://example.com/img.jpg',
            image_urls=['https://example.com/img.jpg'],
        )
        self.sku_cheap = ProductSKU.objects.create(
            spu=self.spu,
            shop_name='京东自营',
            price=99.0,
            original_price=120.0,
            comment_count=100,
            good_comment_count=90,
            platform='jd',
            goods_url='https://example.com/p1',
        )
        self.sku_dear = ProductSKU.objects.create(
            spu=self.spu,
            shop_name='淘宝旗舰店',
            price=109.0,
            comment_count=50,
            good_comment_count=40,
            platform='shopify',
            goods_url='https://example.com/p2',
        )

    def test_load_spu_hits_preserves_gallery_order(self):
        hits = _load_spu_hits(
            ['missing', 'train_test_0'],
            {'train_test_0': 0.77},
            max_spu_hits=5,
        )
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].spu.spu_id, 'train_test_0')
        self.assertEqual(hits[0].recall_score, 0.77)
        self.assertEqual(len(hits[0].skus), 2)

    def test_spu_skus_to_product_items_primary_is_cheapest_sku(self):
        hit = RecallHit(
            spu=self.spu,
            skus=[self.sku_dear, self.sku_cheap],
            recall_score=0.77,
        )
        items = spu_skus_to_product_items([hit])
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item['id'], f'jd-{self.sku_cheap.pk}')
        self.assertEqual(item['spuId'], 'train_test_0')
        self.assertEqual(item['price'], 99.0)
        self.assertEqual(item['recallScore'], 0.77)
        self.assertGreaterEqual(len(item['offers']), 2)

    def test_flat_mapper_one_row_per_sku(self):
        hit = RecallHit(
            spu=self.spu,
            skus=[self.sku_dear, self.sku_cheap],
            recall_score=0.77,
        )
        items = spu_skus_to_flat_product_items([hit])
        self.assertEqual(len(items), 2)
        ids = {it['id'] for it in items}
        self.assertEqual(
            ids,
            {f'jd-{self.sku_cheap.pk}', f'jd-{self.sku_dear.pk}'},
        )
        for it in items:
            self.assertEqual(it['spuId'], 'train_test_0')
            self.assertEqual(it['title'], 'Test Widget')
        self.assertEqual(items[0]['price'], 99.0)
        self.assertEqual(items[1]['price'], 109.0)

    def test_display_prefers_original_title_over_ch(self):
        self.spu.title_ch = '测试小工具'
        self.spu.save(update_fields=['title_ch'])
        hit = RecallHit(spu=self.spu, skus=[self.sku_cheap], recall_score=0.5)
        item = spu_skus_to_flat_product_items([hit])[0]
        self.assertEqual(item['title'], 'Test Widget')

    def test_shopify_shop_type_sanitizes_domestic_shop_name(self):
        hit = RecallHit(spu=self.spu, skus=[self.sku_dear], recall_score=0.5)
        item = spu_skus_to_flat_product_items([hit])[0]
        self.assertEqual(item['platformKey'], 'shopify')
        self.assertEqual(item['platform'], 'Shopify')
        self.assertEqual(item['shopType'], 'Acme 官方店')
        self.assertNotIn('淘宝', item['shopType'])
        self.assertNotIn('旗舰', item['shopType'])

    def test_resolve_shop_type_for_shopify(self):
        self.assertEqual(
            resolve_shop_type('shopify', '淘宝旗舰店', 'Acme'),
            'Acme 官方店',
        )
        self.assertEqual(
            resolve_shop_type('shopify', 'Allbirds Official', ''),
            'Allbirds Official',
        )

    def test_empty_spu_table_yields_no_hits(self):
        hits = _load_spu_hits(['train_test_0'], {'train_test_0': 0.5}, max_spu_hits=5)
        ProductSKU.objects.all().delete()
        hits_no_sku = _load_spu_hits(
            ['train_test_0'], {'train_test_0': 0.5}, max_spu_hits=5,
        )
        self.assertEqual(len(hits), 1)
        self.assertEqual(len(hits_no_sku), 0)
