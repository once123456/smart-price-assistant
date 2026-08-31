from django.urls import path, include
from django.conf import settings
from django.views.static import serve
from django.http import JsonResponse


def health(_request):
    return JsonResponse({'ok': True})


urlpatterns = [
    path('api/v1/', include('compare.api.v1.urls')),
    path('health/', health),
]

if settings.DEBUG:
    urlpatterns += [
        path('media/<path:path>', serve, {'document_root': settings.MEDIA_ROOT}),
    ]
