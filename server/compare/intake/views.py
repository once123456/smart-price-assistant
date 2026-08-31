from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from compare.models import RecognitionTask
from compare.intake import create_task_from_upload, recognize, update_attributes
from compare.intake.http import json_error, parse_json_body
from compare.utils.timing import timed_view


@csrf_exempt
@require_http_methods(['POST'])
@timed_view('upload_media')
def upload_view(request):
    image = request.FILES.get('image')
    if not image:
        return json_error('缺少 image 字段', 400)
    try:
        task_id = create_task_from_upload(image)
        return JsonResponse({'taskId': task_id})
    except Exception as e:
        return json_error(str(e), 500)


@csrf_exempt
@require_http_methods(['POST'])
@timed_view('recognize')
def recognize_view(request):
    body = parse_json_body(request)
    if body is None:
        return json_error('无效 JSON', 400)
    task_id = body.get('taskId')
    if not task_id:
        return json_error('缺少 taskId', 400)
    try:
        result = recognize(task_id, body.get('imageUrl', ''))
        return JsonResponse(result)
    except RecognitionTask.DoesNotExist:
        return json_error('任务不存在', 404)
    except Exception as e:
        return json_error(str(e), 500)


@csrf_exempt
@require_http_methods(['PATCH'])
@timed_view('attributes_apply')
def attributes_view(request):
    body = parse_json_body(request)
    if body is None:
        return json_error('无效 JSON', 400)
    task_id = body.get('taskId')
    if not task_id:
        return json_error('缺少 taskId', 400)
    try:
        result = update_attributes(
            task_id,
            body.get('imageUrl', ''),
            body,
        )
        return JsonResponse(result)
    except RecognitionTask.DoesNotExist:
        return json_error('任务不存在', 404)
    except Exception as e:
        return json_error(str(e), 500)

