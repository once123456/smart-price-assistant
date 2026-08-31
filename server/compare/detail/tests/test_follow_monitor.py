"""降价提醒监控：现价比对与去重。"""
import json

from django.test import TestCase
from django.utils import timezone

from compare.detail.follow import upsert_follow
from compare.detail.follow_monitor import (
    check_alerts_for_device,
    current_price_for_follow,
)
from compare.models import MyFollow, ProductSKU, ProductSPU


class FollowMonitorTests(TestCase):
    def setUp(self):
        self.spu = ProductSPU.objects.create(spu_id='monitor_spu', title='监控测试')
        self.sku_a = ProductSKU.objects.create(
            spu=self.spu,
            shop_name='店A',
            price=320.0,
            platform='jd',
        )
        self.sku_b = ProductSKU.objects.create(
            spu=self.spu,
            shop_name='店B',
            price=280.0,
            platform='tmall',
        )
        self.device_id = 'monitor-device'
        self.product_a = f'jd-{self.sku_a.pk}'
        self.product_b = f'jd-{self.sku_b.pk}'

    def test_spu_scope_uses_min_price(self):
        follow = MyFollow.objects.create(
            device_id=self.device_id,
            spu_id='monitor_spu',
            scope='spu',
            sku_id=0,
            target_price=300.0,
            anchor_price=320.0,
            product_id=self.product_a,
            is_active=True,
        )
        price = current_price_for_follow(follow)
        self.assertEqual(price, 280.0)

    def test_sku_scope_single_price(self):
        follow = MyFollow.objects.create(
            device_id=self.device_id,
            spu_id='monitor_spu',
            scope='sku',
            sku_id=self.sku_a.pk,
            target_price=330.0,
            anchor_price=320.0,
            product_id=self.product_a,
            is_active=True,
        )
        self.assertEqual(current_price_for_follow(follow), 320.0)

    def test_check_triggers_when_at_or_below_target(self):
        upsert_follow(
            device_id=self.device_id,
            spu_id='monitor_spu',
            scope='spu',
            product_id=self.product_a,
            target_price=300,
            anchor_price=320,
            title='监控商品',
        )
        result = check_alerts_for_device(self.device_id)
        self.assertEqual(result['checked'], 1)
        self.assertEqual(len(result['triggered']), 1)
        self.assertEqual(result['triggered'][0]['currentPrice'], 280.0)

    def test_no_repeat_for_same_target(self):
        row = MyFollow.objects.create(
            device_id=self.device_id,
            spu_id='monitor_spu',
            scope='spu',
            sku_id=0,
            target_price=300.0,
            anchor_price=320.0,
            product_id=self.product_a,
            is_active=True,
            alert_notified_at=timezone.now(),
            alert_notified_target=300.0,
        )
        result = check_alerts_for_device(self.device_id)
        self.assertEqual(result['checked'], 1)
        self.assertEqual(result['triggered'], [])
        row.refresh_from_db()
        self.assertIsNotNone(row.alert_notified_at)

    def test_upsert_new_target_resets_notified_and_retriggers(self):
        MyFollow.objects.create(
            device_id=self.device_id,
            spu_id='monitor_spu',
            scope='spu',
            sku_id=0,
            target_price=300.0,
            anchor_price=320.0,
            product_id=self.product_a,
            is_active=True,
            alert_notified_at=timezone.now(),
            alert_notified_target=300.0,
        )
        upsert_follow(
            device_id=self.device_id,
            spu_id='monitor_spu',
            scope='spu',
            product_id=self.product_a,
            target_price=290,
            anchor_price=320,
        )
        result = check_alerts_for_device(self.device_id)
        self.assertEqual(len(result['triggered']), 1)
        self.assertEqual(result['triggered'][0]['targetPrice'], 290.0)


class FollowCheckApiTests(TestCase):
    def setUp(self):
        spu = ProductSPU.objects.create(spu_id='api_monitor_spu', title='API')
        self.sku = ProductSKU.objects.create(
            spu=spu,
            shop_name='店',
            price=250.0,
            platform='jd',
        )
        self.device_id = 'api-monitor-device'
        upsert_follow(
            device_id=self.device_id,
            spu_id='api_monitor_spu',
            scope='sku',
            sku_id=self.sku.pk,
            product_id=f'jd-{self.sku.pk}',
            target_price=260,
            anchor_price=280,
            title='API 商品',
        )

    def test_post_follow_check(self):
        resp = self.client.post(
            '/api/v1/follow/check',
            data=json.dumps({'deviceId': self.device_id}),
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body['checked'], 1)
        self.assertEqual(len(body['triggered']), 1)
        self.assertEqual(body['triggered'][0]['currentPrice'], 250.0)
