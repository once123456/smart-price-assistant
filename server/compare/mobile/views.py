"""Mobile BFF 薄路由：仅校验参数并调 orchestration。"""
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from compare.intake.http import json_error, parse_json_body
from compare.models import RecognitionTask
from compare.orchestration.flow import (
    VersionConflictError,
    get_mobile_result,
    run_recognition_flow,
    update_attributes_and_refresh,
)
from compare.utils.timing import timed_view


@csrf_exempt
@require_http_methods(['POST'])
@timed_view('recognition_flow')
def recognition_flow_view(request):
    body = parse_json_body(request)
    if body is None:
        return json_error('无效 JSON', 400)
    task_id = body.get('taskId')
    if not task_id:
        return json_error('缺少 taskId', 400)
    try:
        bundle = run_recognition_flow(task_id, body.get('imageUrl', ''))
        return JsonResponse(bundle)
    except RecognitionTask.DoesNotExist:
        return json_error('任务不存在', 404)
    except Exception as e:
        return json_error(str(e), 500)


@csrf_exempt
@require_http_methods(['GET'])
def result_view(request):
    task_id = request.GET.get('taskId')
    if not task_id:
        return json_error('缺少 taskId', 400)
    try:
        bundle = get_mobile_result(task_id)
        return JsonResponse(bundle)
    except RecognitionTask.DoesNotExist:
        return json_error('任务不存在', 404)
    except Exception as e:
        return json_error(str(e), 500)


@csrf_exempt
@require_http_methods(['PATCH'])
@timed_view('mobile_attributes_apply')
def result_attributes_view(request, task_id: str):
    body = parse_json_body(request)
    if body is None:
        return json_error('无效 JSON', 400)
    client_version = body.get('version')
    if client_version is not None:
        try:
            client_version = int(client_version)
        except (TypeError, ValueError):
            return json_error('version 须为整数', 400)
    try:
        bundle = update_attributes_and_refresh(task_id, body, client_version)
        return JsonResponse(bundle)
    except VersionConflictError as e:
        return json_error(str(e), 409)
    except RecognitionTask.DoesNotExist:
        return json_error('任务不存在', 404)
    except Exception as e:
        return json_error(str(e), 500)
