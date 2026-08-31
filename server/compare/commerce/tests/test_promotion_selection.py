"""全量优惠列表与用户 opted_out 勾选测试。"""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from compare.commerce.unified_reader import compute_offer_for_sku
from compare.commerce.schemas import UserStateSummary
from compare.models import JdPromotion, ProductSKU, ProductSPU, UserPromotionState


class PromotionSelectionTests(TestCase):
    def setUp(self):
        spu = ProductSPU.objects.create(spu_id='promo-select-spu', title='测试商品')
        self.sku = ProductSKU.objects.create(
            spu=spu,
            shop_name='测试旗舰店',
            price=399.0,
            platform='jd',
        )
        self.now = timezone.now()
        self.device_id = 'promo-select-device'
        self.promos = []
        specs = [
            ('大额券', 30.0, False, True),
            ('中额券', 20.0, False, False),
            ('可叠加小券', 10.0, True, True),
        ]
        for title, amount, stackable, claim_required in specs:
            promo = JdPromotion.objects.create(
                spu_id=spu.spu_id,
                sku_id=None,
                platform_key='jd',
                promotion_type='coupon',
                title=title,
                raw_text=title,
                discount_amount=amount,
                start_at=self.now - timedelta(days=1),
                end_at=self.now + timedelta(days=7),
                is_claim_required=claim_required,
                is_stackable=stackable,
                status='active',
            )
            self.promos.append(promo)
            if claim_required:
                UserPromotionState.objects.create(
                    device_id=self.device_id,
                    platform_key='jd',
                    promotion_model='jd_promotions',
                    promotion_id=promo.pk,
                    claimed=True,
                    used=False,
                    eligible=True,
                    opted_out=False,
                )

    def test_returns_all_promotions(self):
        user = UserStateSummary(device_id=self.device_id)
        offer = compute_offer_for_sku(
            platform_key='jd',
            product_id=f'jd-{self.sku.pk}',
            list_price=399.0,
            shop_name='测试旗舰店',
            spu_id='promo-select-spu',
            user_state=user,
            sku_pk=self.sku.pk,
        )
        self.assertEqual(len(offer['promotions']), 3)
        titles = {p['title'] for p in offer['promotions']}
        self.assertEqual(titles, {'大额券', '中额券', '可叠加小券'})

    def test_opted_out_reduces_savings(self):
        best = max(self.promos, key=lambda p: float(p.discount_amount))
        UserPromotionState.objects.filter(
            device_id=self.device_id,
            promotion_id=best.pk,
        ).update(opted_out=True)

        user = UserStateSummary(device_id=self.device_id)
        offer = compute_offer_for_sku(
            platform_key='jd',
            product_id=f'jd-{self.sku.pk}',
            list_price=399.0,
            shop_name='测试旗舰店',
            spu_id='promo-select-spu',
            user_state=user,
            sku_pk=self.sku.pk,
        )
        opted = next(p for p in offer['promotions'] if p['title'] == '大额券')
        self.assertTrue(opted['opted_out'])
        self.assertFalse(opted['usable'])
        self.assertEqual(opted['blocked_reason'], '用户已取消使用')

        savings_before_best = 30.0 + 10.0
        savings_after = 399.0 - offer['final_reachable_price']
        self.assertLess(savings_after, savings_before_best - 0.01)
