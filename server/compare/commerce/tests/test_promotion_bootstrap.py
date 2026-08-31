"""促销 bootstrap：auto-claim 不覆盖用户 opted_out。"""
from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone

from compare.commerce.promotion_bootstrap import auto_claim_promotions_for_device
from compare.models import JdPromotion, UserPromotionState


class PromotionBootstrapTests(TestCase):
    def setUp(self):
        self.device_id = 'bootstrap-device'
        self.spu_id = 'bootstrap-spu'
        now = timezone.now()
        self.promo = JdPromotion.objects.create(
            spu_id=self.spu_id,
            sku_id=None,
            platform_key='jd',
            promotion_type='coupon',
            title='需领券',
            raw_text='test',
            discount_amount=25.0,
            start_at=now - timedelta(days=1),
            end_at=now + timedelta(days=7),
            is_claim_required=True,
            status='active',
        )
        UserPromotionState.objects.create(
            device_id=self.device_id,
            platform_key='jd',
            promotion_model='jd_promotions',
            promotion_id=self.promo.pk,
            claimed=True,
            used=False,
            eligible=True,
            opted_out=True,
        )

    @override_settings(PROMOTION_AUTO_CLAIM=True)
    def test_auto_claim_preserves_opted_out(self):
        auto_claim_promotions_for_device(self.device_id, [self.spu_id])
        state = UserPromotionState.objects.get(
            device_id=self.device_id,
            promotion_id=self.promo.pk,
        )
        self.assertTrue(state.opted_out)
        self.assertTrue(state.claimed)
