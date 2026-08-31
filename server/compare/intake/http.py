import json

from django.http import JsonResponse


def json_error(message: str, status: int = 400):
    return JsonResponse({'error': message}, status=status)


def parse_json_body(request):
    try:
        if not request.body:
            return {}
        return json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return None
