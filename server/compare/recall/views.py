from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from compare.intake.http import json_error, parse_json_body
from compare.models import RecognitionTask
from compare.recall import fetch_products, fetch_platform_summary, fetch_smart_cards
from compare.utils.timing import timed_view
import json


@csrf_exempt
@require_http_methods(['GET'])
def smart_cards_view(request):
    task_id = request.GET.get('taskId')
    if not task_id:
        return json_error('缺少 taskId', 400)
    try:
        task = RecognitionTask.objects.filter(task_id=task_id).first()
        attrs = task.attributes if task else None
        cards = fetch_smart_cards(task_id, attrs)
        return JsonResponse({'cards': cards})
    except Exception as e:
        return json_error(str(e), 500)


@csrf_exempt
@require_http_methods(['GET'])
@timed_view('platform_summary')
def platform_summary_view(request):
    task_id = request.GET.get('taskId')
    device_id = request.GET.get('deviceId') or ''
    if not task_id:
        return json_error('缺少 taskId', 400)
    try:
        result = fetch_platform_summary(task_id, device_id=device_id)
        return JsonResponse(result)
    except Exception as e:
        return json_error(str(e), 500)


@csrf_exempt
@require_http_methods(['POST'])
@timed_view('products_list')
def products_view(request):
    body = parse_json_body(request)
    if body is None:
        return json_error('无效 JSON', 400)
    if not body.get('taskId'):
        return json_error('缺少 taskId', 400)
    try:
        # 观测：在无 Network 面板时用于确认客户端是否带上 filters/sort
        # 用 ensure_ascii=True 避免 Windows 控制台编码导致 UnicodeEncodeError 进而 500。
        debug_line = {
            'taskId': body.get('taskId'),
            'sort': body.get('sort'),
            'sortOrder': body.get('sortOrder') or body.get('sortDir'),
            'filters': body.get('filters') or {},
        }
        print('[products_view]', json.dumps(debug_line, ensure_ascii=True))
        result = fetch_products(body)
        return JsonResponse(result)
    except Exception as e:
        return json_error(str(e), 500)
