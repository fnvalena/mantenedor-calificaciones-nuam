from django.urls import path

from . import views

app_name = "auditoria"

urlpatterns = [
    path("log/", views.consultar_log, name="consultar_log"),
    path("log/<int:pk>/", views.ver_detalle, name="ver_detalle"),
    path("seguridad/", views.consultar_seguridad, name="consultar_seguridad"),
]