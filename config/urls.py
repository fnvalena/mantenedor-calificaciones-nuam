"""
URL configuration for config project.

The urlpatterns list routes URLs to views.
For more information:
https://docs.djangoproject.com/en/5.2/topics/http/urls/
"""

from django.contrib import admin
from django.contrib.auth.views import LogoutView
from django.urls import include, path
from django.views.generic import RedirectView

from cuentas.views import IniciarSesionView

urlpatterns = [
    path("calificaciones/", include("calificaciones.urls")),
    path("cargas/", include("cargas.urls")),
    path("auditoria/", include("auditoria.urls")),
    path("", RedirectView.as_view(pattern_name="cuentas:inicio", permanent=False)),
    path("accounts/login/", IniciarSesionView.as_view(), name="login"),
    path("admin/", admin.site.urls),
    path("accounts/logout/", LogoutView.as_view(), name="logout"),
    path("cuentas/", include("cuentas.urls")),
]
