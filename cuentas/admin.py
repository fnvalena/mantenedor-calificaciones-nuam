from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Corredor, Usuario


@admin.register(Corredor)
class CorredorAdmin(admin.ModelAdmin):
    list_display = ("razon_social", "rut", "activo")
    search_fields = ("razon_social", "rut")


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("Seguridad", {"fields": ("debe_cambiar_clave",)}),
        ("Negocio", {"fields": ("corredor",)}),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        (None, {"fields": ("email", "debe_cambiar_clave", "corredor")}),
    )

    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "corredor",
        "is_staff",
        "is_active",
        "debe_cambiar_clave",
    )
