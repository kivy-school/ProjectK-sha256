from __future__ import annotations

from django.urls import URLPattern, path

from . import views

urlpatterns: list[URLPattern] = [
    path('', views.index),
    path('favicon.ico', views.no_icon),
    path('api/state', views.state),
    path('api/preview', views.preview),
    path('api/builds', views.start),
    path('api/builds/<int:number>', views.build),
    path('api/builds/<int:number>/cancel', views.cancel),
    path('api/wheels', views.wheels),
    path('<path:path>', views.asset),
]
