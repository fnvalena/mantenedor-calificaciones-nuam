from django.urls import path

from . import views

app_name = "calificaciones"
urlpatterns = [
    path("", views.buscar, name="buscar"),
    path("nueva/", views.editar, name="crear"),
    path("<int:pk>/editar/", views.editar, name="editar"),
    path("<int:pk>/eliminar/", views.eliminar, name="eliminar"),
]
