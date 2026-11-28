from django.core.paginator import Paginator
from django.shortcuts import render

from cuentas.permisos import administrador_required, login_required

from .consultas import registros_autorizados
from .models import LogSeguridad


@login_required
def consultar_log(request):
    registros = registros_autorizados(request).order_by("-fecha_hora", "-pk")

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
