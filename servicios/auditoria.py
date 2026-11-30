from auditoria.models import LogSeguridad, RegistroLog


def registrar_seguridad(
    request, evento, *, usuario=None, afectado=None, usuario_ingresado="", detalle=None
):
    if usuario is None and request is not None:
        candidato = getattr(request, "user", None)
        if candidato is not None and candidato.is_authenticated:
            usuario = candidato
    return LogSeguridad.objects.create(
        usuario=usuario,
        usuario_afectado=afectado,
        usuario_ingresado=str(usuario_ingresado)[:150],
        evento=evento,
        ip=(request.META.get("REMOTE_ADDR", "") if request else "")[:45],
        detalle=detalle or {},
    )


def registrar_cambio(
    *,
    usuario,
    corredor_id,
    registro_id,
    accion,
    antes,
    despues,
    forma="MANUAL",
    carga=None,
):
    return RegistroLog.objects.create(
        usuario=usuario,
        corredor_id=corredor_id,
        registro_id=registro_id,
        accion=accion,
        antes=antes,
        despues=despues,
        forma=forma,
        carga=carga,
    )
