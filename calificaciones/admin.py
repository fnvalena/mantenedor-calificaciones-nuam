from django.contrib import admin

from .models import Instrumento, Mercado

# Los catálogos se mantienen desde Django Admin. Las calificaciones pasan por servicios.
admin.site.register(Mercado)
admin.site.register(Instrumento)
