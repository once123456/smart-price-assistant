from django.urls import path

from compare.mobile import views

urlpatterns = [
    path(
        'recognition-flow',
        views.recognition_flow_view,
        name='mobile-recognition-flow',
    ),
    path('result', views.result_view, name='mobile-result'),
    path(
        'result/<str:task_id>/attributes',
        views.result_attributes_view,
        name='mobile-result-attributes',
    ),
]
