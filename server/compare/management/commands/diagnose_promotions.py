"""诊断优惠券数据与 platform-summary API 是否对齐。"""
from django.core.management.base import BaseCommand

from compare.commerce.unified_reader import fetch_promotions_for_spu
from compare.models import PLATFORM_PROMOTION_MODELS, RecognitionTask
from compare.recall.service import fetch_platform_summary, recall_flat_items


class Command(BaseCommand):
    help = 'Diagnose promotion DB vs recall spuIds vs platform-summary API'

    def add_arguments(self, parser):
        parser.add_argument('--task-id', required=True, help='Recognition taskId')
        parser.add_argument(
            '--device-id',
            default='test-device-detail',
            help='Device ID for platform-summary (default test-device-detail)',
        )

    def handle(self, *args, **options):
        task_id = options['task_id'].strip()
        device_id = (options['device_id'] or '').strip()

        self.stdout.write('=== Promotion table counts (active) ===')
        total_active = 0
        for platform_key, model in PLATFORM_PROMOTION_MODELS.items():
            count = model.objects.filter(status='active').count()
            total_active += count
            self.stdout.write(f'  {platform_key}: {count}')
        self.stdout.write(f'  TOTAL active: {total_active}')
        if total_active == 0:
            self.stdout.write(self.style.WARNING(
                '  No active promotions — run: python manage.py seed_promotions --clear '
                f'--task-id {task_id} --device-id {device_id}',
            ))

        task = RecognitionTask.objects.filter(task_id=task_id).first()
        if not task:
            self.stderr.write(self.style.ERROR(f'Task not found: {task_id}'))
            return

        task_version = task.version or 1
        items, recall_label = recall_flat_items(
            task_id,
            task_version=task_version,
            card_id='lowest_price',
            use_cache=False,
        )
        spu_ids = sorted({(it.get('spuId') or '').strip() for it in items if it.get('spuId')})
        self.stdout.write(f'\n=== Recall ({recall_label}) spuIds: {len(spu_ids)} ===')
        for sid in spu_ids[:10]:
            self.stdout.write(f'  {sid}')
        if len(spu_ids) > 10:
            self.stdout.write(f'  ... +{len(spu_ids) - 10} more')

        self.stdout.write('\n=== fetch_promotions_for_spu hits ===')
        if not spu_ids:
            self.stdout.write(self.style.WARNING('  No spuIds from recall — check image/vector recall'))
        for sid in spu_ids[:5]:
            promos = fetch_promotions_for_spu(sid)
            active = [p for p in promos if getattr(p, 'status', '') == 'active']
            self.stdout.write(f'  {sid}: {len(promos)} total, {len(active)} active')

        self.stdout.write('\n=== platform-summary API ===')
        try:
            payload = fetch_platform_summary(task_id, device_id=device_id)
        except Exception as exc:
            self.stderr.write(self.style.ERROR(f'  fetch_platform_summary failed: {exc}'))
            return

        platforms = payload.get('platforms') or []
        offers = payload.get('platformOffers') or []
        self.stdout.write(f'  platforms: {len(platforms)}')
        for p in platforms:
            pk = p.get('platformKey')
            mc = p.get('maxSavings', 0)
            hc = p.get('hasCoupon', False)
            self.stdout.write(f'    {pk}: maxSavings={mc}, hasCoupon={hc}')
        for o in offers:
            od = o.to_dict() if hasattr(o, 'to_dict') else o
            pk = od.get('platform_key', '')
            promos = od.get('promotions') or []
            ms = od.get('final_reachable_price')
            self.stdout.write(
                f'    offer {pk}: promotions={len(promos)}, reachable={ms}',
            )

        if total_active > 0 and spu_ids and not any(
            len(fetch_promotions_for_spu(s)) > 0 for s in spu_ids[:3]
        ):
            self.stdout.write(self.style.WARNING(
                '\nVerdict: DB has promotions but spu_id mismatch — '
                f're-run seed_promotions --task-id {task_id}',
            ))
        elif total_active == 0:
            self.stdout.write(self.style.WARNING('\nVerdict: DATA — seed promotions first'))
        else:
            self.stdout.write(self.style.SUCCESS('\nVerdict: data + alignment look OK'))
