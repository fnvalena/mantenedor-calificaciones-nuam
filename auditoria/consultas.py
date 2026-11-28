from django.core.exceptions import PermissionDenied

from servicios.auditoria import registrar_seguridad

from .models import RegistroLog


def puede_consultar_log(usuario):
    if (
        not usuario.is_authenticated
        or not usuario.is_active
        or usuario.is_superuser
        or usuario.corredor_id is None
        or not usuario.corredor.activo
    ):
        return False
    roles = set(
        usuario.groups.filter(name__in=("corredor", "administrador")).values_list(
            "name", flat=True
        )
    )
    return roles == {"corredor"}


def registros_autorizados(request):
    """Con login_required en la vista, delimita el listado y las búsquedas por ID."""
    if not puede_consultar_log(request.user):
        registrar_seguridad(request, "ACCESO_DENEGADO")
        raise PermissionDenied(
            "No tienes permiso para consultar el log de calificaciones."
        )

    return RegistroLog.objects.filter(
        corredor_id=request.user.corredor_id
    ).select_related("usuario", "carga")
