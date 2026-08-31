from django.urls import path

from compare.commerce import views

urlpatterns = [
    path(
        'platform-promotions/preference',
        views.platform_promotion_preference_view,
        name='platform-promotion-preference',
    ),
]
