"""当前 SKU 购买决策与优惠步骤测试。"""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from compare.commerce.offer_comparator import build_rule_purchase_decision
from compare.commerce.schemas import UnifiedPlatformOffer, UserStateSummary
from compare.commerce.unified_reader import compute_offer_for_sku, fetch_promotions_for_product
from compare.models import JdPromotion, ProductSKU, ProductSPU, UserPromotionState


class RulePurchaseDecisionTests(TestCase):
    def test_rule_decision_steps_for_current_item(self):
        current = UnifiedPlatformOffer(
            platform_key='jd',
            platform_label='京东',
            product_id='jd-1',
            list_price=399.0,
            coupon_price=379.0,
            final_reachable_price=379.0,
            reachable=False,
            best_promotion_titles=['测试店铺券'],
            blocked_reasons=[],
            required_actions=['领取「测试店铺券」'],
            shop_name='测试旗舰店',
        )
        decision = build_rule_purchase_decision(
            current,
            {'title': '测试手机', 'shopType': '测试旗舰店'},
            ['拼多多理论更低但新人券不可用'],
        )
        self.assertEqual(decision['recommended_platform'], 'jd')
        self.assertIn('当前', decision['summary'])
        self.assertNotIn('建议去', decision['summary'])
        titles = ' '.join(s['title'] for s in decision['steps'])
        self.assertIn('领取', titles)
        self.assertGreater(len(decision['steps']), 2)
        self.assertTrue(decision['warnings'])


class CurrentSkuOfferTests(TestCase):
    def setUp(self):
        spu = ProductSPU.objects.create(spu_id='test-spu-1', title='测试商品')
        self.sku = ProductSKU.objects.create(
            spu=spu,
            shop_name='测试旗舰店',
            price=399.0,
            platform='jd',
        )
        self.spu_id = spu.spu_id
        self.now = timezone.now()
        self.promo = JdPromotion.objects.create(
            spu_id=self.spu_id,
            sku_id=None,
            platform_key='jd',
            promotion_type='coupon',
            title='测试店铺券',
            raw_text='test',
            discount_amount=20.0,
            start_at=self.now - timedelta(days=1),
            end_at=self.now + timedelta(days=7),
            is_claim_required=True,
            status='active',
        )
        UserPromotionState.objects.create(
            device_id='test-device-detail',
            platform_key='jd',
            promotion_model='jd_promotions',
            promotion_id=self.promo.pk,
            claimed=False,
            used=False,
            eligible=True,
        )

    def test_fetch_promotions_by_spu_and_sku(self):
        promos = fetch_promotions_for_product(self.spu_id, 'jd', sku_pk=self.sku.pk)
        self.assertTrue(any(p['title'] == '测试店铺券' for p in promos))

    def test_compute_offer_includes_claim_action(self):
        user = UserStateSummary(device_id='test-device-detail', cart_subtotal=0)
        offer = compute_offer_for_sku(
            platform_key='jd',
            product_id=f'jd-{self.sku.pk}',
            list_price=399.0,
            shop_name='测试店',
            spu_id=self.spu_id,
            sku_pk=self.sku.pk,
            user_state=user,
        )
        self.assertTrue(any('领取' in a for a in offer['required_actions']))
