from django.urls import path

from . import views

app_name = "cuentas"

urlpatterns = [
    path("usuarios/", views.listar_usuarios, name="lista_usuarios"),
    path("usuarios/crear/", views.crear_usuario, name="crear_usuario"),
    path(
        "usuarios/<int:usuario_id>/estado/",
        views.cambiar_estado_usuario,
        name="cambiar_estado_usuario",
    ),
    path(
        "usuarios/<int:usuario_id>/rol/",
        views.cambiar_rol_usuario,
        name="cambiar_rol_usuario",
    ),
    path("inicio/", views.inicio, name="inicio"),
    path(
        "clave/cambiar/",
        views.CambiarClaveObligatorioView.as_view(),
        name="cambiar_clave",
    ),
]
