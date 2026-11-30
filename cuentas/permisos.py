"""Autorización común: sesión, rol de negocio y permiso de Django."""

from functools import wraps

from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied


def requiere_rol(rol):
    def decorar(vista):
        @login_required
        @wraps(vista)
        def protegida(request, *args, **kwargs):
            permitido = request.user.groups.filter(name=rol).exists()
            # Un superusuario puede gestionar cuentas, pero no saltar el rol corredor.
            if rol == "administrador" and request.user.is_superuser:
                permitido = True
            # Un operador con rol "corredor" pero sin corredor asignado no
            # tiene calificaciones que ver ni compartir con nadie.
            if rol == "corredor" and request.user.corredor_id is None:
                permitido = False
            if not permitido:
                from servicios.auditoria import registrar_seguridad

                registrar_seguridad(request, "ACCESO_DENEGADO")
                raise PermissionDenied("No tienes permiso para acceder.")
            return vista(request, *args, **kwargs)

        return protegida

    return decorar


administrador_required = requiere_rol("administrador")
corredor_required = requiere_rol("corredor")

__all__ = [
    "login_required",
    "permission_required",
    "administrador_required",
    "corredor_required",
]
