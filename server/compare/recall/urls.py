from django.urls import path

from compare.recall import views

urlpatterns = [
    path('smart-cards', views.smart_cards_view, name='smart-cards'),
    path('platform-summary', views.platform_summary_view, name='platform-summary'),
    path('products', views.products_view, name='products'),
]
