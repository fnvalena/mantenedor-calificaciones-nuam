from django.core.paginator import Paginator
from django.shortcuts import render

from cuentas.permisos import administrador_required, login_required

from .models import LogSeguridad, RegistroLog


@login_required
def consultar_log(request):
    es_administrador = (
        request.user.is_superuser
        or request.user.groups.filter(name="administrador").exists()
    )

    registros = RegistroLog.objects.select_related("usuario", "carga").order_by(
        "-fecha_hora"
    )

    # Un operador ve los movimientos de su corredor (compartidos entre sus
    # operadores), no solo los propios; el administrador ve todo.
    if not es_administrador:
        registros = registros.filter(usuario__corredor_id=request.user.corredor_id)

    accion = request.GET.get("accion")
    if accion:
        registros = registros.filter(accion=accion)

    paginador = Paginator(registros, 25)
    pagina = paginador.get_page(request.GET.get("pagina"))

    return render(
        request,
        "auditoria/consultar_log.html",
        {
            "pagina": pagina,
            "es_administrador": es_administrador,
            "accion_seleccionada": accion or "",
        },
    )


@administrador_required
def consultar_seguridad(request):
    eventos = LogSeguridad.objects.select_related(
        "usuario", "usuario_afectado"
    ).order_by("-fecha_hora")

    evento = request.GET.get("evento")
    if evento:
        eventos = eventos.filter(evento=evento)

    paginador = Paginator(eventos, 25)
    pagina = paginador.get_page(request.GET.get("pagina"))

    return render(
        request,
        "auditoria/consultar_seguridad.html",
        {"pagina": pagina, "evento_seleccionado": evento or ""},
    )