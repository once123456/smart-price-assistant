"""Commerce API：用户优惠勾选持久化。"""
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from compare.intake.http import json_error, parse_json_body
from compare.models import RecognitionTask, UserPromotionState
from compare.recall.list_cache import invalidate_platform_ai_cache, platform_ai_cache_key
from compare.recall.mapper import normalize_platform_key


@csrf_exempt
@require_http_methods(['PATCH'])
def platform_promotion_preference_view(request):
    body = parse_json_body(request)
    if body is None:
        return json_error('无效 JSON', 400)

    device_id = (body.get('deviceId') or '').strip()
    platform_key = normalize_platform_key(body.get('platformKey') or '')
    promotion_model = (body.get('promotionModel') or '').strip()
    promotion_id = body.get('promotionId')
    opted_out = body.get('optedOut')
    task_id = (body.get('taskId') or '').strip()

    if not device_id:
        return json_error('缺少 deviceId', 400)
    if not platform_key:
        return json_error('缺少 platformKey', 400)
    if not promotion_model:
        return json_error('缺少 promotionModel', 400)
    if promotion_id is None:
        return json_error('缺少 promotionId', 400)
    if opted_out is None:
        return json_error('缺少 optedOut', 400)

    try:
        promo_pk = int(promotion_id)
    except (TypeError, ValueError):
        return json_error('promotionId 须为整数', 400)

    UserPromotionState.objects.update_or_create(
        device_id=device_id,
        platform_key=platform_key,
        promotion_model=promotion_model,
        promotion_id=promo_pk,
        defaults={
            'opted_out': bool(opted_out),
            'eligible': True,
            'ineligible_reason': '',
        },
    )

    if task_id:
        task = RecognitionTask.objects.filter(task_id=task_id).first()
        task_version = (task.version if task else None) or 1
        cache_key = platform_ai_cache_key(
            task_id, task_version=task_version, device_id=device_id,
        )
        invalidate_platform_ai_cache(cache_key)

    return JsonResponse({
        'ok': True,
        'deviceId': device_id,
        'platformKey': platform_key,
        'promotionModel': promotion_model,
        'promotionId': promo_pk,
        'optedOut': bool(opted_out),
    })
