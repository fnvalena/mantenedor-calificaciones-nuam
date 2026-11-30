import hashlib
import json

from django.contrib import messages
from django.core import signing
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from cuentas.permisos import corredor_required, permission_required
from servicios.calculo import ErrorCalculo
from servicios.calificaciones import CAMPOS_EDITABLES, ServicioCalificaciones

from .forms import BusquedaForm, CalificacionForm


def huella_formulario(datos):
    contenido = {
        k: datos.getlist(k)
        for k in sorted(datos)
        if k not in {"csrfmiddlewaretoken", "accion", "confirmacion"}
    }
    return hashlib.sha256(json.dumps(contenido, sort_keys=True).encode()).hexdigest()


@corredor_required
@permission_required("calificaciones.view_calificacion", raise_exception=True)
def buscar(request):
    form = BusquedaForm(request.GET)
    registros = ServicioCalificaciones.buscar(request.user)
    if form.is_valid():
        datos = form.cleaned_data
        if datos["mercado"]:
            registros = registros.filter(instrumento__mercado=datos["mercado"])
        if datos["origen"] == "CORREDOR":
            registros = registros.filter(corredor_id=request.user.corredor_id)
        elif datos["origen"]:
            registros = registros.filter(origen=datos["origen"])
        if datos["ejercicio"]:
            registros = registros.filter(ejercicio=datos["ejercicio"])
        for nombre, _ in form.columnas_tabla:
            valor = datos.get(f"col_{nombre}")
            if valor in (None, ""):
                continue
            if nombre.startswith("factor_") and nombre != "factor_actualizacion":
                registros = registros.filter(
                    factores__num_columna=int(nombre[7:]), factores__factor=valor
                )
            elif nombre == "instrumento":
                registros = registros.filter(instrumento__codigo__icontains=valor)
            elif nombre == "descripcion":
                registros = registros.filter(descripcion__icontains=valor)
            elif nombre == "origen" and valor == "CORREDOR":
                registros = registros.filter(corredor_id=request.user.corredor_id)
            else:
                registros = registros.filter(
                    **{nombre: valor == "1" if nombre == "isfut" else valor}
                )
    else:
        registros = registros.none()
    pagina = Paginator(registros, 8).get_page(request.GET.get("page"))
    filas = []
    for registro in pagina:
        factores = {f.num_columna: f.factor for f in registro.factores.all()}
        filas.append(
            (
                registro,
                [factores.get(c) for c in [8, 9, 10]],
                [factores.get(c) for c in range(11, 38)],
            )
        )
    parametros = request.GET.copy()
    parametros.pop("page", None)
    return render(
        request,
        "calificaciones/listado.html",
        {
            "form": form,
            "pagina": pagina,
            "filas": filas,
            "columnas": range(8, 38),
            "filtros": parametros.urlencode(),
        },
    )


@corredor_required
@require_http_methods(["GET", "POST"])
def editar(request, pk=None):
    permiso = (
        "calificaciones.change_calificacion"
        if pk is not None
        else "calificaciones.add_calificacion"
    )
    if not request.user.has_perm(permiso):
        from django.core.exceptions import PermissionDenied

        raise PermissionDenied("No tienes permiso para esta operación.")
    registro = (
        ServicioCalificaciones.propia(request.user, pk) if pk is not None else None
    )
    continuar = request.method == "POST" and request.POST.get("accion") == "continuar"
    etapa = "evento" if request.method == "GET" and pk is None else "factores"
    form = CalificacionForm(
        request.POST if request.method == "POST" else None,
        instance=registro,
        solo_evento=continuar,
    )
    vista_previa = None
    confirmacion = None
    valido = form.is_valid() if request.method == "POST" else False
    if continuar and not valido:
        etapa = "evento"
    if request.method == "POST" and valido and not continuar:
        vista_previa = sorted(form.factores.items())
        huella = huella_formulario(request.POST)
        confirmacion = signing.dumps(
            {"usuario": request.user.pk, "huella": huella},
            salt="vista-previa-calificacion",
        )
        if request.POST.get("accion") == "grabar":
            try:
                anterior = signing.loads(
                    request.POST.get("confirmacion", ""),
                    salt="vista-previa-calificacion",
                    max_age=900,
                )
                if anterior != {"usuario": request.user.pk, "huella": huella}:
                    raise signing.BadSignature()
            except signing.BadSignature:
                form.add_error(
                    None,
                    "Primero calcula y revisa los datos actuales. Si cambiaste un campo, vuelve a calcular.",
                )
                vista_previa = None
                return render(
                    request,
                    "calificaciones/formulario.html",
                    {"form": form, "registro": registro},
                )
            try:
                ServicioCalificaciones.guardar(
                    request.user,
                    {n: form.cleaned_data[n] for n in CAMPOS_EDITABLES},
                    modo=form.cleaned_data["modo"],
                    montos=form.montos,
                    factores=form.factores,
                    pk=pk,
                )
            except (ValidationError, ErrorCalculo) as exc:
                form.add_error(
                    None,
                    "; ".join(exc.messages)
                    if isinstance(exc, ValidationError)
                    else str(exc),
                )
            except IntegrityError:
                form.add_error(
                    None,
                    "Ya existe una calificación para ese evento. Revisa la lista y modifica la existente.",
                )
            else:
                messages.success(request, "Calificación guardada correctamente.")
                return redirect("calificaciones:buscar")
    return render(
        request,
        "calificaciones/formulario.html",
        {
            "form": form,
            "registro": registro,
            "vista_previa": vista_previa,
            "confirmacion": confirmacion,
            "etapa": etapa,
            "suma_factores": sum(v for c, v in vista_previa if c <= 19)
            if vista_previa
            else sum(
                (form.factores.get(c, 0) for c in range(8, 20))
                if hasattr(form, "factores")
                else (
                    fila.factor
                    for fila in registro.factores.all()
                    if fila.num_columna <= 19
                )
                if registro
                else []
            ),
        },
    )


@corredor_required
@permission_required("calificaciones.delete_calificacion", raise_exception=True)
@require_http_methods(["GET", "POST"])
def eliminar(request, pk):
    registro = ServicioCalificaciones.propia(request.user, pk)
    if request.method == "POST":
        ServicioCalificaciones.eliminar(request.user, pk)
        messages.success(
            request, "Calificación eliminada. Su historial se conserva en auditoría."
        )
        return redirect("calificaciones:buscar")
    return render(request, "calificaciones/eliminar.html", {"registro": registro})
