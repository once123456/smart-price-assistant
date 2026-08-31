from django.urls import path

from compare.intake import views

urlpatterns = [
    path('upload', views.upload_view, name='upload'),
    path('recognize', views.recognize_view, name='recognize'),
    path('attributes', views.attributes_view, name='attributes'),
]
