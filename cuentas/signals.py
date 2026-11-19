from axes.signals import user_locked_out
from django.contrib.auth.signals import (
    user_logged_in,
    user_logged_out,
    user_login_failed,
)
from django.db.models.signals import post_migrate
from django.dispatch import receiver

from servicios.auditoria import registrar_seguridad


@receiver(post_migrate, dispatch_uid="cuentas.inicializar_roles")
def inicializar_roles(sender, using, **kwargs):
    if sender.name not in {"cuentas", "calificaciones"}:
        return
    from django.contrib.auth.models import Group, Permission

    for nombre in ("administrador", "corredor"):
        Group.objects.using(using).get_or_create(name=nombre)
    if sender.name == "cuentas":
        grupo = Group.objects.using(using).get(name="administrador")
        permisos = Permission.objects.using(using).filter(
            content_type__app_label="cuentas",
            codename__in=["add_usuario", "view_usuario", "change_usuario"],
        )
    else:
        grupo = Group.objects.using(using).get(name="corredor")
        permisos = Permission.objects.using(using).filter(
            content_type__app_label="calificaciones", content_type__model="calificacion"
        )
    grupo.permissions.add(*permisos)


@receiver(user_logged_in)
def login_ok(sender, request, user, **kwargs):
    registrar_seguridad(request, "LOGIN_OK", usuario=user)


@receiver(user_logged_out)
def logout(sender, request, user, **kwargs):
    registrar_seguridad(request, "LOGOUT", usuario=user)


@receiver(user_login_failed)
def login_fallido(sender, credentials, request, **kwargs):
    registrar_seguridad(
        request, "LOGIN_FALLIDO", usuario_ingresado=credentials.get("username", "")
    )


@receiver(user_locked_out)
def bloqueo(sender, request, username, **kwargs):
    registrar_seguridad(request, "BLOQUEO", usuario_ingresado=username or "")
