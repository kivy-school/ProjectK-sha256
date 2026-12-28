from __future__ import annotations

from django.urls import URLPattern, path

from . import views

urlpatterns: list[URLPattern] = [
    path('', views.index),
    # The page has no icon; a browser asks for these all the same.
    path('favicon.ico', views.no_icon),
    path('apple-touch-icon.png', views.no_icon),
    path('apple-touch-icon-precomposed.png', views.no_icon),
    path('api/state', views.state),
    path('api/settings', views.settings),
    path('api/preview', views.preview),
    path('api/export', views.export),
    path('api/builds', views.start),
    path('api/builds/<int:number>', views.build),
    path('api/builds/<int:number>/cancel', views.cancel),
    path('api/wheels', views.wheels),
    path('<path:path>', views.asset),
]
