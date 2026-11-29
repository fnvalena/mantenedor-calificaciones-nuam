from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render

from cuentas.permisos import administrador_required, login_required

from .consultas import registros_autorizados
from .models import LogSeguridad
from .presentacion import construir_detalle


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


@login_required
def ver_detalle(request, pk):
    # registros_autorizados ya aplica el mismo filtro que el listado: un
    # evento de otra corredora simplemente no está en la consulta (404), y un
    # perfil sin permiso (administrador, usuario sin corredora, etc.) recibe
    # el 403 que ella misma levanta.
    registro = get_object_or_404(
        registros_autorizados(request).select_related("usuario", "carga"), pk=pk
    )
    return render(
        request,
        "auditoria/ver_detalle.html",
        {"registro": registro, "detalle": construir_detalle(registro)},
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
