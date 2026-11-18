from django.urls import path
from . import views

app_name = "cuentas"

urlpatterns = [
    path("usuarios/crear/", views.crear_usuario, name="crear_usuario"),
    path("inicio/", views.inicio, name="inicio"),
    path(
    "clave/cambiar/",
    views.CambiarClaveObligatorioView.as_view(),
    name="cambiar_clave",
),
]