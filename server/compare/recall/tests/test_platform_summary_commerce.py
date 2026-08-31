"""平台总结层与 commerce 真实优惠集成测试。"""
from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from compare.commerce.offer_comparator import compare_task_platforms
from compare.commerce.schemas import UnifiedPlatformOffer, UserStateSummary
from compare.models import JdPromotion, ProductSKU, ProductSPU, UserPromotionState
from compare.recall.platform_summary import (
    _discount_from_offer,
    build_platform_summary,
)
from compare.recall.service import fetch_platform_summary


class DiscountFromOfferTests(TestCase):
    def test_maps_savings_from_reachable_price(self):
        offer = UnifiedPlatformOffer(
            platform_key='jd',
            platform_label='京东',
            product_id='jd-1',
            list_price=500.0,
            coupon_price=475.0,
            final_reachable_price=475.0,
            reachable=True,
            best_promotion_titles=['平台券'],
        )
        discount = _discount_from_offer(offer)
        self.assertTrue(discount['hasCoupon'])
        self.assertEqual(discount['maxSavings'], 25.0)
        self.assertIn('平台券', discount['discountTags'])

    def test_claim_action_without_savings(self):
        offer = UnifiedPlatformOffer(
            platform_key='jd',
            platform_label='京东',
            product_id='jd-1',
            list_price=500.0,
            coupon_price=475.0,
            final_reachable_price=500.0,
            reachable=False,
            required_actions=['领取「SPU通用店铺券」'],
        )
        discount = _discount_from_offer(offer)
        self.assertTrue(discount['hasCoupon'])
        self.assertEqual(discount['maxSavings'], 0.0)
        self.assertIn('需领券', discount['discountTags'])


class BuildPlatformSummaryCommerceTests(TestCase):
    def test_platform_card_uses_real_offer_not_mock(self):
        offer = UnifiedPlatformOffer(
            platform_key='jd',
            platform_label='京东',
            product_id='jd-1',
            list_price=399.0,
            coupon_price=374.0,
            final_reachable_price=374.0,
            reachable=True,
            best_promotion_titles=['SPU通用店铺券'],
        )
        items = [{
            'id': 'jd-1',
            'price': 399.0,
            'platform': '京东',
            'spuId': 'test-spu-1',
            'recallScore': 0.9,
        }]
        payload = build_platform_summary(
            'task-1',
            items,
            platform_offers={'jd': offer},
        )
        platform = payload['platforms'][0]
        self.assertEqual(platform['maxSavings'], 25.0)
        self.assertTrue(platform['hasCoupon'])
        self.assertIn('SPU通用店铺券', platform['discountTags'])

    def test_ranks_by_effective_price_not_recall_volume(self):
        jd_offer = UnifiedPlatformOffer(
            platform_key='jd',
            platform_label='京东',
            product_id='jd-1',
            list_price=25.67,
            coupon_price=25.67,
            final_reachable_price=25.67,
            reachable=True,
        )
        shopify_offer = UnifiedPlatformOffer(
            platform_key='shopify',
            platform_label='Shopify',
            product_id='sf-1',
            list_price=25.35,
            coupon_price=0.35,
            final_reachable_price=0.35,
            reachable=False,
            best_promotion_titles=['SPU通用店铺券'],
        )
        items = [
            {'id': 'jd-1', 'price': 25.67, 'platform': '京东', 'platformKey': 'jd', 'recallScore': 0.9},
            {'id': 'jd-2', 'price': 30.0, 'platform': '京东', 'platformKey': 'jd', 'recallScore': 0.8},
            {'id': 'sf-1', 'price': 25.35, 'platform': 'Shopify', 'platformKey': 'shopify', 'recallScore': 0.7},
        ]
        payload = build_platform_summary(
            'task-2',
            items,
            platform_offers={'jd': jd_offer, 'shopify': shopify_offer},
        )
        self.assertEqual(payload['recommendedPlatformKey'], 'shopify')
        self.assertEqual(payload['platforms'][0]['platformKey'], 'shopify')


class CompareTaskPlatformsIntegrationTests(TestCase):
    def setUp(self):
        spu = ProductSPU.objects.create(spu_id='commerce-spu-1', title='测试商品')
        self.sku = ProductSKU.objects.create(
            spu=spu,
            shop_name='测试旗舰店',
            price=399.0,
            platform='jd',
        )
        self.now = timezone.now()
        self.promo = JdPromotion.objects.create(
            spu_id=spu.spu_id,
            sku_id=None,
            platform_key='jd',
            promotion_type='coupon',
            title='SPU通用店铺券',
            raw_text='test',
            discount_amount=25.0,
            start_at=self.now - timedelta(days=1),
            end_at=self.now + timedelta(days=7),
            is_claim_required=True,
            status='active',
        )
        UserPromotionState.objects.create(
            device_id='dev-commerce-test',
            platform_key='jd',
            promotion_model='jd_promotions',
            promotion_id=self.promo.pk,
            claimed=False,
            used=False,
            eligible=True,
        )

    def test_recall_items_drive_real_savings(self):
        items = [{
            'id': f'jd-{self.sku.pk}',
            'price': 399.0,
            'platform': '京东',
            'spuId': 'commerce-spu-1',
            'shopType': '测试旗舰店',
        }]
        user = UserStateSummary(device_id='dev-commerce-test')
        offers, summary = compare_task_platforms(items, user)
        payload = build_platform_summary(
            'task-2',
            items,
            platform_offers={o.platform_key: o for o in offers},
        )
        jd = next(p for p in payload['platforms'] if p['platformKey'] == 'jd')
        self.assertGreater(jd['maxSavings'], 0)
        self.assertEqual(summary.comparison[0]['platform'], 'jd')
        self.assertIn('领取', ' '.join(offers[0].required_actions))


class FetchPlatformSummaryOffersTests(TestCase):
    def test_response_includes_platform_offers_with_promotions(self):
        spu = ProductSPU.objects.create(spu_id='summary-offer-spu', title='测试')
        sku = ProductSKU.objects.create(
            spu=spu,
            shop_name='旗舰店',
            price=399.0,
            platform='jd',
        )
        now = timezone.now()
        JdPromotion.objects.create(
            spu_id=spu.spu_id,
            platform_key='jd',
            promotion_type='coupon',
            title='测试券A',
            raw_text='a',
            discount_amount=15.0,
            start_at=now - timedelta(days=1),
            end_at=now + timedelta(days=3),
            is_claim_required=False,
            status='active',
        )
        JdPromotion.objects.create(
            spu_id=spu.spu_id,
            platform_key='jd',
            promotion_type='coupon',
            title='测试券B',
            raw_text='b',
            discount_amount=10.0,
            start_at=now - timedelta(days=1),
            end_at=now + timedelta(days=3),
            is_claim_required=False,
            status='active',
        )
        items = [{
            'id': f'jd-{sku.pk}',
            'price': 399.0,
            'platform': '京东',
            'spuId': spu.spu_id,
        }]
        with patch('compare.recall.service.recall_flat_items', return_value=(items, 'test')):
            payload = fetch_platform_summary('task-offers', device_id='guest')
        offers = payload.get('platformOffers') or []
        jd_offer = next((o for o in offers if o['platform_key'] == 'jd'), None)
        self.assertIsNotNone(jd_offer)
        self.assertGreaterEqual(len(jd_offer['promotions']), 2)
