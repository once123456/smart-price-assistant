from django.urls import path

from compare.detail import views

urlpatterns = [
    path('price-trend', views.price_trend_view, name='price-trend'),
    path('purchase-plan', views.purchase_plan_view, name='purchase-plan'),
    path('follow', views.follow_add_view, name='follow-add'),
    path('follow/remove', views.follow_remove_view, name='follow-remove'),
    path('follow/status', views.follow_status_view, name='follow-status'),
    path('follow/list', views.follow_list_view, name='follow-list'),
    path('follow/check', views.follow_check_view, name='follow-check'),
]
