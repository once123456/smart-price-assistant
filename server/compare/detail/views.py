from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from compare.detail import (
    fetch_price_trend,
    fetch_purchase_plans,
    get_follow_status,
    list_follows,
    remove_follow,
    upsert_follow,
)
from compare.detail.follow import ShopScopeNotAvailable
from compare.detail.follow_monitor import check_alerts_for_device
from compare.intake.http import json_error, parse_json_body
from compare.utils.timing import timed_view


@csrf_exempt
@require_http_methods(['GET'])
@timed_view('price_trend')
def price_trend_view(request):
    task_id = request.GET.get('taskId')
    product_id = request.GET.get('productId')
    if not task_id:
        return json_error('缺少 taskId', 400)
    try:
        result = fetch_price_trend(task_id, product_id)
        return JsonResponse(result)
    except Exception as e:
        return json_error(str(e), 500)


@csrf_exempt
@require_http_methods(['GET'])
@timed_view('purchase_plan')
def purchase_plan_view(request):
    task_id = request.GET.get('taskId')
    product_id = request.GET.get('productId')
    device_id = request.GET.get('deviceId') or ''
    user_id = request.GET.get('userId') or ''
    if not task_id or not product_id:
        return json_error('缺少 taskId 或 productId', 400)
    try:
        result = fetch_purchase_plans(
            task_id, product_id, device_id=device_id, user_id=user_id,
        )
        return JsonResponse(result)
    except Exception as e:
        return json_error(str(e), 500)


def _follow_params_from_body(body: dict) -> dict:
    return {
        'device_id': body.get('deviceId') or '',
        'spu_id': body.get('spuId') or '',
        'scope': body.get('scope') or 'spu',
        'sku_id': body.get('skuId'),
        'shop_name': body.get('shopName') or '',
        'platform': body.get('platform') or '',
        'product_id': body.get('productId') or '',
        'user_id': body.get('userId') or '',
        'target_price': body.get('targetPrice'),
        'anchor_price': body.get('anchorPrice'),
        'task_id': body.get('taskId') or '',
        'title': body.get('title') or '',
    }


def _follow_params_from_query(request) -> dict:
    return {
        'device_id': request.GET.get('deviceId') or '',
        'spu_id': request.GET.get('spuId') or '',
        'scope': request.GET.get('scope') or 'spu',
        'sku_id': request.GET.get('skuId'),
        'shop_name': request.GET.get('shopName') or '',
        'platform': request.GET.get('platform') or '',
        'product_id': request.GET.get('productId') or '',
    }


@csrf_exempt
@require_http_methods(['POST'])
def follow_add_view(request):
    body = parse_json_body(request)
    if body is None:
        return json_error('无效 JSON', 400)
    params = _follow_params_from_body(body)
    if not params['device_id']:
        return json_error('缺少 deviceId', 400)
    if not params['spu_id'] and not params['product_id']:
        return json_error('缺少 spuId 或 productId', 400)
    try:
        result = upsert_follow(**params)
        return JsonResponse(result)
    except ShopScopeNotAvailable:
        return json_error('暂未开放店铺级降价提醒 SHOP_SCOPE_NOT_AVAILABLE', 400)
    except ValueError as e:
        return json_error(str(e), 400)
    except Exception as e:
        return json_error(str(e), 500)


@csrf_exempt
@require_http_methods(['DELETE', 'POST'])
def follow_remove_view(request):
    body = parse_json_body(request) or {}
    params = _follow_params_from_body(body)
    if not params['device_id']:
        params['device_id'] = request.GET.get('deviceId') or ''
    if not params['spu_id']:
        params['spu_id'] = request.GET.get('spuId') or ''
    if params['scope'] == 'spu' and not body.get('scope'):
        params['scope'] = request.GET.get('scope') or 'spu'
    if params['sku_id'] is None:
        raw = request.GET.get('skuId')
        params['sku_id'] = int(raw) if raw else None
    if not params['product_id']:
        params['product_id'] = request.GET.get('productId') or ''
    if not params['device_id']:
        return json_error('缺少 deviceId', 400)
    if not params['spu_id'] and not params['product_id']:
        return json_error('缺少 spuId 或 productId', 400)
    try:
        ok = remove_follow(
            device_id=params['device_id'],
            spu_id=params['spu_id'],
            scope=params['scope'],
            sku_id=params['sku_id'],
            shop_name=params['shop_name'],
            platform=params['platform'],
            product_id=params['product_id'],
        )
        return JsonResponse({
            'ok': ok,
            'spuId': params['spu_id'] or None,
            'scope': params['scope'],
        })
    except ValueError as e:
        return json_error(str(e), 400)
    except Exception as e:
        return json_error(str(e), 500)


@csrf_exempt
@require_http_methods(['GET'])
def follow_status_view(request):
    params = _follow_params_from_query(request)
    if not params['device_id']:
        return json_error('缺少 deviceId', 400)
    if not params['spu_id'] and not params['product_id']:
        return json_error('缺少 spuId 或 productId', 400)
    try:
        follow = get_follow_status(**params)
        return JsonResponse({
            'following': follow is not None,
            'follow': follow,
        })
    except ValueError as e:
        return json_error(str(e), 400)
    except Exception as e:
        return json_error(str(e), 500)


@csrf_exempt
@require_http_methods(['POST'])
def follow_check_view(request):
    body = parse_json_body(request)
    if body is None:
        return json_error('无效 JSON', 400)
    device_id = (body.get('deviceId') or '').strip()
    if not device_id:
        return json_error('缺少 deviceId', 400)
    try:
        result = check_alerts_for_device(device_id, persist=True)
        return JsonResponse(result)
    except ValueError as e:
        return json_error(str(e), 400)
    except Exception as e:
        return json_error(str(e), 500)


@csrf_exempt
@require_http_methods(['GET'])
def follow_list_view(request):
    device_id = request.GET.get('deviceId') or ''
    scope = request.GET.get('scope') or None
    if not device_id:
        return json_error('缺少 deviceId', 400)
    try:
        items = list_follows(device_id, scope=scope)
        return JsonResponse({'items': items, 'total': len(items)})
    except ValueError as e:
        return json_error(str(e), 400)
    except Exception as e:
        return json_error(str(e), 500)
