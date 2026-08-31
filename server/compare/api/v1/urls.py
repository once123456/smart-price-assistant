from django.urls import path, include

from . import views

urlpatterns = [
    path('mobile/', include('compare.mobile.urls')),
    path('', include('compare.intake.urls')),
    path('', include('compare.recall.urls')),
    path('', include('compare.commerce.urls')),
    path('', include('compare.detail.urls')),
    path('nl-filter', views.nl_filter_view, name='nl-filter'),
    path('nl-session', views.nl_session_view, name='nl-session'),
    path('personalized-rank', views.personalized_rank_view, name='personalized-rank'),
]
