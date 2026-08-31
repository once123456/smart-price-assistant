import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from compare.llm.nl_query.session import persist_session, rebuild_state_from_tags
from compare.orchestration.effective_query import body_field
from compare.providers.registry import get_nl_parser
from compare.home.personalized import fetch_personalized_rank


def _json_error(message: str, status: int = 400):
    return JsonResponse({'error': message}, status=status)


def _parse_json(request):
    try:
        if not request.body:
            return {}
        return json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return None


@csrf_exempt
@require_http_methods(['POST'])
def nl_filter_view(request):
    body = _parse_json(request)
    if body is None:
        return _json_error('无效 JSON', 400)
    query = body.get('query', '')
    if not query:
        return _json_error('缺少 query', 400)
    task_id = body.get('taskId') or body.get('task_id') or None
    existing_tags = body_field(body, 'existingTags', 'nlTags', 'nl_tags')
    existing_supplement = body_field(body, 'existingSupplement', 'supplementJson', 'supplement_json')
    result = get_nl_parser().parse_filter(
        query,
        task_id=task_id,
        existing_tags=existing_tags,
        existing_supplement=existing_supplement,
    )
    return JsonResponse(result, json_dumps_params={'ensure_ascii': False})


@csrf_exempt
@require_http_methods(['POST'])
def nl_session_view(request):
    """同步 NL 标签会话到 DB（删标签后客户端调用）。"""
    body = _parse_json(request)
    if body is None:
        return _json_error('无效 JSON', 400)
    task_id = body.get('taskId') or body.get('task_id')
    if not task_id:
        return _json_error('缺少 taskId', 400)
    tags = body_field(body, 'tags', 'nlTags', 'nl_tags')
    if tags is None:
        tags = []
    if not isinstance(tags, list):
        return _json_error('tags 须为数组', 400)
    supplement = body_field(body, 'supplementJson', 'supplement_json')
    if supplement is None:
        rebuilt = rebuild_state_from_tags(tags)
        supplement = rebuilt.get('supplementJson') or {}
    elif not isinstance(supplement, dict):
        supplement = {}
    ok = persist_session(task_id, tags=tags, supplement=supplement)
    return JsonResponse({'ok': ok, 'persisted': ok})


@csrf_exempt
@require_http_methods(['POST'])
def personalized_rank_view(request):
    body = _parse_json(request)
    if body is None:
        return _json_error('无效 JSON', 400)
    try:
        result = fetch_personalized_rank(body)
        return JsonResponse(result)
    except Exception as e:
        return _json_error(str(e), 500)
