"""写入各平台模拟优惠与用户优惠状态。"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from compare.models import (
    PLATFORM_PROMOTION_MODELS,
    PLATFORM_PROMOTION_TABLES,
    ProductSKU,
    UserPromotionState,
)
from compare.recall.mapper import normalize_platform_key

TEST_DEVICE_ID = 'test-device-detail'

SCENARIO_TEMPLATES = [
  {'promotion_type': 'coupon', 'title': '店铺券立减', 'discount': 30, 'claim': True, 'stack': False, 'status': 'active'},
  {'promotion_type': 'coupon', 'title': '平台券', 'discount': 50, 'claim': True, 'stack': True, 'status': 'active'},
  {'promotion_type': 'coupon', 'title': '已过期券', 'discount': 80, 'claim': True, 'stack': False, 'status': 'expired'},
  {'promotion_type': 'coupon', 'title': '未开始券', 'discount': 40, 'claim': True, 'stack': False, 'status': 'upcoming'},
  {'promotion_type': 'member', 'title': '会员专享券', 'discount': 60, 'member': True, 'claim': True, 'status': 'active'},
  {'promotion_type': 'new_user', 'title': '新人专享券', 'discount': 100, 'new_user': True, 'claim': True, 'status': 'active'},
  {'promotion_type': 'threshold', 'title': '满300减30', 'discount': 30, 'threshold': 300, 'status': 'active'},
  {'promotion_type': 'threshold', 'title': '满500减80', 'discount': 80, 'threshold': 500, 'status': 'active'},
  {'promotion_type': 'subsidy', 'title': '平台补贴', 'discount': 20, 'stack': True, 'status': 'active'},
  {'promotion_type': 'subsidy', 'title': '平台特色活动', 'discount': 15, 'status': 'active', 'extra': True},
]


def _time_window(now, status):
    if status == 'expired':
        return now - timedelta(days=30), now - timedelta(days=1)
    if status == 'upcoming':
        return now + timedelta(days=1), now + timedelta(days=30)
    return now - timedelta(days=7), now + timedelta(days=14)


def _resolve_priority_spu_ids(task_id: str, spu_ids: list[str]) -> set[str]:
    out = {s.strip() for s in spu_ids if s and s.strip()}
    if not task_id:
        return out
    from compare.models import RecognitionTask
    from compare.recall.service import recall_flat_items

    task = RecognitionTask.objects.filter(task_id=task_id.strip()).first()
    task_version = (task.version if task else None) or 1
    items, _ = recall_flat_items(
        task_id.strip(),
        task_version=task_version,
        card_id='lowest_price',
        use_cache=False,
    )
    for it in items:
        sid = (it.get('spuId') or '').strip()
        if sid:
            out.add(sid)
    return out


def _write_user_states(device_ids: list[str], platform_key: str, table: str, promo, defaults: dict) -> None:
    """仅新建用户状态；已存在记录保留 claimed / opted_out 等用户选择。"""
    for device_id in device_ids:
        UserPromotionState.objects.get_or_create(
            device_id=device_id,
            platform_key=platform_key,
            promotion_model=table,
            promotion_id=promo.pk,
            defaults=defaults,
        )


def _seed_spu_universal_coupon(
    spu_id: str,
    platform_key: str,
    model,
    table: str,
    now,
    device_ids: list[str],
    created_promos: list,
) -> None:
    start_at, end_at = _time_window(now, 'active')
    promo, _ = model.objects.update_or_create(
        spu_id=spu_id,
        sku_id=None,
        platform_key=platform_key,
        title=f'SPU通用店铺券 ({platform_key})',
        defaults={
            'promotion_type': 'coupon',
            'raw_text': 'SPU 级通用店铺券',
            'discount_amount': 25.0,
            'threshold_amount': None,
            'start_at': start_at,
            'end_at': end_at,
            'is_claim_required': True,
            'is_member_only': False,
            'is_new_user_only': False,
            'is_stackable': False,
            'status': 'active',
            'extra_json': {},
        },
    )
    created_promos.append((platform_key, table, promo))
    _write_user_states(
        device_ids,
        platform_key,
        table,
        promo,
        {
            'claimed': False,
            'used': False,
            'eligible': True,
            'ineligible_reason': '',
            'opted_out': False,
        },
    )


class Command(BaseCommand):
    help = 'Seed platform promotions (10 per platform) and test user promotion states'

    def add_arguments(self, parser):
        parser.add_argument('--clear', action='store_true', help='Clear existing promotion data')
        parser.add_argument(
            '--device-id',
            action='append',
            dest='device_ids',
            default=[],
            help='Device ID for UserPromotionState (repeatable; default test-device-detail)',
        )
        parser.add_argument(
            '--task-id',
            default='',
            help='Recognition taskId; seed SPU-level coupons for recall hit spuIds',
        )
        parser.add_argument(
            '--spu-ids',
            nargs='*',
            default=[],
            help='Explicit SPU IDs to seed SPU-level coupons (merged with --task-id)',
        )
        parser.add_argument(
            '--ensure-min-active',
            type=int,
            default=0,
            metavar='N',
            help='If active promotion count < N, seed without requiring --clear',
        )

    def handle(self, *args, **options):
        ensure_min = int(options.get('ensure_min_active') or 0)
        if ensure_min > 0 and not options['clear']:
            active_count = sum(
                m.objects.filter(status='active').count()
                for m in PLATFORM_PROMOTION_MODELS.values()
            )
            if active_count >= ensure_min:
                self.stdout.write(
                    self.style.SUCCESS(
                        f'Skip seed: {active_count} active promotions (>= {ensure_min})',
                    ),
                )
                return
            self.stdout.write(
                f'Active promotions {active_count} < {ensure_min}; seeding...',
            )

        if options['clear']:
            for model in PLATFORM_PROMOTION_MODELS.values():
                model.objects.all().delete()
            UserPromotionState.objects.all().delete()
            self.stdout.write('Cleared promotion data')

        device_ids = options['device_ids'] or [TEST_DEVICE_ID]
        priority_spu_ids = _resolve_priority_spu_ids(
            options.get('task_id') or '',
            options.get('spu_ids') or [],
        )

        now = timezone.now()
        skus = list(ProductSKU.objects.select_related('spu').order_by('id')[:50])
        if not skus:
            self.stderr.write('No ProductSKU found; run product import first')
            return

        created_promos = []
        for pi, (platform_key, model) in enumerate(PLATFORM_PROMOTION_MODELS.items()):
            table = PLATFORM_PROMOTION_TABLES[platform_key]
            for si, tmpl in enumerate(SCENARIO_TEMPLATES):
                sku = skus[(pi * 10 + si) % len(skus)]
                spu_id = sku.spu.spu_id if sku.spu_id else f'spu-{sku.pk}'
                status = tmpl.get('status', 'active')
                start_at, end_at = _time_window(now, status)
                extra = {'platform_feature': f'{platform_key}_special'} if tmpl.get('extra') else {}

                promo, _ = model.objects.update_or_create(
                    spu_id=spu_id,
                    sku_id=sku.pk,
                    platform_key=platform_key,
                    title=f'{tmpl["title"]} ({platform_key})',
                    defaults={
                        'promotion_type': tmpl['promotion_type'],
                        'raw_text': f'{tmpl["title"]} 原始活动说明',
                        'discount_amount': float(tmpl['discount']),
                        'threshold_amount': tmpl.get('threshold'),
                        'start_at': start_at,
                        'end_at': end_at,
                        'is_claim_required': tmpl.get('claim', False),
                        'is_member_only': tmpl.get('member', False),
                        'is_new_user_only': tmpl.get('new_user', False),
                        'is_stackable': tmpl.get('stack', False),
                        'status': status,
                        'extra_json': extra,
                    },
                )
                created_promos.append((platform_key, table, promo))

        # SPU 级优惠：前 30 个 SKU 所在 SPU 均可命中（sku_id=null）
        spu_platform_done: set[tuple[str, str]] = set()
        for sku in skus[:30]:
            if not sku.spu_id:
                continue
            spu_id = sku.spu.spu_id
            platform_key = normalize_platform_key(sku.platform or 'shopify')
            if (spu_id, platform_key) in spu_platform_done:
                continue
            spu_platform_done.add((spu_id, platform_key))
            model = PLATFORM_PROMOTION_MODELS.get(platform_key)
            if not model:
                continue
            table = PLATFORM_PROMOTION_TABLES[platform_key]
            _seed_spu_universal_coupon(
                spu_id, platform_key, model, table, now, device_ids, created_promos,
            )

        # 优先覆盖 recall / 显式指定的 SPU（各平台均写入 SPU 级券）
        for spu_id in sorted(priority_spu_ids):
            for platform_key, model in PLATFORM_PROMOTION_MODELS.items():
                table = PLATFORM_PROMOTION_TABLES[platform_key]
                _seed_spu_universal_coupon(
                    spu_id, platform_key, model, table, now, device_ids, created_promos,
                )

        state_specs = [
            (0, {'claimed': True, 'used': False, 'eligible': True}),
            (1, {'claimed': True, 'used': True, 'eligible': False, 'ineligible_reason': '优惠券已使用'}),
            (4, {'claimed': False, 'eligible': False, 'ineligible_reason': '需开通平台会员'}),
            (5, {'claimed': False, 'eligible': False, 'ineligible_reason': '仅限新人用户'}),
            (6, {'claimed': True, 'used': False, 'eligible': False, 'ineligible_reason': '未满满减门槛'}),
        ]
        for idx, (platform_key, table, promo) in enumerate(created_promos[:25]):
            spec = None
            for spec_idx, st in state_specs:
                if idx % 10 == spec_idx and platform_key == 'jd':
                    spec = st
                    break
            if platform_key == 'jd' and promo.promotion_type in ('coupon', 'threshold'):
                if promo.title.startswith('SPU通用'):
                    continue
                defaults = spec or {'claimed': promo.is_claim_required, 'used': False, 'eligible': True}
                for device_id in device_ids:
                    UserPromotionState.objects.update_or_create(
                        device_id=device_id,
                        platform_key=platform_key,
                        promotion_model=table,
                        promotion_id=promo.pk,
                        defaults={
                            'claimed': defaults.get('claimed', False),
                            'used': defaults.get('used', False),
                            'eligible': defaults.get('eligible', True),
                            'ineligible_reason': defaults.get('ineligible_reason', ''),
                            'opted_out': defaults.get('opted_out', False),
                        },
                    )

        extra = ''
        if priority_spu_ids:
            extra = f'; priority SPUs: {", ".join(sorted(priority_spu_ids)[:5])}'
            if len(priority_spu_ids) > 5:
                extra += f' (+{len(priority_spu_ids) - 5} more)'
        self.stdout.write(
            self.style.SUCCESS(
                f'Seeded {len(created_promos)} promotions across 5 platforms '
                f'for device(s): {", ".join(device_ids)}{extra}',
            ),
        )
