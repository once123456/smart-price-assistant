"""PATCH platform-promotions/preference API 测试。"""
import json

from django.test import TestCase

from compare.models import UserPromotionState


class PlatformPromotionPreferenceApiTests(TestCase):
    def test_patch_opted_out(self):
        resp = self.client.patch(
            '/api/v1/platform-promotions/preference',
            data=json.dumps({
                'deviceId': 'pref-api-device',
                'platformKey': 'jd',
                'promotionModel': 'jd_promotions',
                'promotionId': 99,
                'optedOut': True,
            }),
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertTrue(body['ok'])
        self.assertTrue(body['optedOut'])

        state = UserPromotionState.objects.get(
            device_id='pref-api-device',
            promotion_id=99,
        )
        self.assertTrue(state.opted_out)
