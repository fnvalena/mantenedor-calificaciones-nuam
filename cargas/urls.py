from django.urls import path
from . import views

app_name = "cargas"
urlpatterns = [
    path("plantilla/<str:tipo>/", views.plantilla, name="plantilla"),
    path("", views.subir, name="subir"),
    path("<int:pk>/confirmar/", views.confirmar, name="confirmar"),
]
