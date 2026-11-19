"""
URL configuration for config project.

The urlpatterns list routes URLs to views.
For more information:
https://docs.djangoproject.com/en/5.2/topics/http/urls/
"""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('django.contrib.auth.urls')),
    path("cuentas/", include("cuentas.urls")),
]