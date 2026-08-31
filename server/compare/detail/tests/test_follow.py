"""降价关注：spuId 校正与改价。"""
import json

from django.test import TestCase

from compare.detail.follow import get_follow_status, upsert_follow
from compare.models import MyFollow, ProductSKU, ProductSPU


class FollowSpuCanonicalizeTests(TestCase):
    def setUp(self):
        self.spu = ProductSPU.objects.create(spu_id='follow_test_spu', title='测试 SPU')
        self.sku = ProductSKU.objects.create(
            spu=self.spu,
            shop_name='测试店',
            price=399.0,
            platform='jd',
        )
        self.product_id = f'jd-{self.sku.pk}'
        self.device_id = 'follow-test-device'

    def test_upsert_wrong_spu_id_scope_sku_corrects_to_db(self):
        result = upsert_follow(
            device_id=self.device_id,
            spu_id='jd-9999',
            scope='sku',
            sku_id=self.sku.pk,
            product_id=self.product_id,
            target_price=350,
            anchor_price=399,
            title='测试商品',
        )
        self.assertEqual(result['spuId'], 'follow_test_spu')
        self.assertEqual(result['scope'], 'sku')
        self.assertEqual(result['skuId'], self.sku.pk)
        self.assertEqual(result['targetPrice'], 350.0)

        row = MyFollow.objects.get(
            device_id=self.device_id,
            spu_id='follow_test_spu',
            scope='sku',
        )
        self.assertEqual(row.product_id, self.product_id)

    def test_get_status_wrong_spu_id_with_product_id(self):
        upsert_follow(
            device_id=self.device_id,
            spu_id='follow_test_spu',
            scope='spu',
            product_id=self.product_id,
            target_price=360,
            anchor_price=399,
        )
        found = get_follow_status(
            device_id=self.device_id,
            spu_id='jd-wrong',
            scope='spu',
            product_id=self.product_id,
        )
        self.assertIsNotNone(found)
        self.assertEqual(found['spuId'], 'follow_test_spu')
        self.assertEqual(found['targetPrice'], 360.0)

    def test_upsert_updates_target_price(self):
        upsert_follow(
            device_id=self.device_id,
            spu_id='follow_test_spu',
            scope='spu',
            product_id=self.product_id,
            target_price=360,
            anchor_price=399,
        )
        updated = upsert_follow(
            device_id=self.device_id,
            spu_id='jd-wrong',
            scope='spu',
            product_id=self.product_id,
            target_price=320,
            anchor_price=399,
        )
        self.assertEqual(updated['targetPrice'], 320.0)
        self.assertEqual(
            MyFollow.objects.filter(
                device_id=self.device_id,
                spu_id='follow_test_spu',
                is_active=True,
            ).count(),
            1,
        )


class FollowApiTests(TestCase):
    def setUp(self):
        self.spu = ProductSPU.objects.create(spu_id='follow_api_spu', title='API SPU')
        self.sku = ProductSKU.objects.create(
            spu=self.spu,
            shop_name='API店',
            price=290.0,
            platform='jd',
        )
        self.product_id = f'jd-{self.sku.pk}'
        self.device_id = 'follow-api-device'

    def test_post_follow_wrong_spu_id_returns_200(self):
        resp = self.client.post(
            '/api/v1/follow',
            data=json.dumps({
                'deviceId': self.device_id,
                'spuId': self.product_id,
                'scope': 'sku',
                'skuId': self.sku.pk,
                'productId': self.product_id,
                'targetPrice': 280,
                'anchorPrice': 290,
                'title': 'API 测试',
            }),
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body['spuId'], 'follow_api_spu')
        self.assertEqual(body['targetPrice'], 280.0)
