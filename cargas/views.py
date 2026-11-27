import csv
import hashlib

from bson import ObjectId
from django.contrib import messages
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from pymongo.errors import PyMongoError

from cuentas.permisos import corredor_required
from servicios.importacion import importar
from servicios.validacion import ValidadorCarga

from . import repositorio_mongo
from .models import CargaMasiva


@corredor_required
def subir(request):
    tipo = request.POST.get("tipo", request.GET.get("tipo", "factores"))
    contexto = {"tipo": tipo}
    if request.method == "POST":
        try:
            archivo = request.FILES.get("archivo")
            if not archivo or not archivo.name.lower().endswith(".csv"):
                raise ValueError("Selecciona un archivo CSV.")
            contenido = archivo.read(ValidadorCarga.limite + 1)
            filas = ValidadorCarga.leer(contenido, tipo)
            with transaction.atomic():
                carga = CargaMasiva.objects.create(
                    usuario=request.user,
                    tipo=tipo,
                    nombre_archivo=archivo.name,
                    hash_sha256=hashlib.sha256(contenido).hexdigest(),
                    id_documento_mongo=str(ObjectId()),
                )
                repositorio_mongo.guardar(carga, contenido)
            contexto.update(carga=carga, filas=filas[:20], total=len(filas))
        except ValueError as exc:
            contexto["error"] = str(exc)
        except PyMongoError:
            contexto["error"] = (
                "El archivo no está disponible en MongoDB. Vuelve a intentar."
            )
    return render(request, "cargas/carga.html", contexto)


@corredor_required
@require_POST
def confirmar(request, pk):
    try:
        with transaction.atomic():
            carga = get_object_or_404(
                CargaMasiva.objects.select_for_update(), pk=pk, usuario=request.user
            )
            if not carga.filas_ok:
                original = repositorio_mongo.recuperar(carga)
                importar(carga, ValidadorCarga.leer(original, carga.tipo))
        messages.success(request, f"Carga confirmada: {carga.filas_ok} filas.")
        return redirect("calificaciones:buscar")
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("cargas:subir")
    except (PyMongoError, IntegrityError):
        messages.error(
            request,
            "La carga no pudo confirmarse. Revisa el original y vuelve a intentarlo.",
        )
        return redirect("cargas:subir")


@corredor_required
def plantilla(request, tipo):
    if tipo not in ("factores", "montos"):
        return HttpResponse(status=404)
    respuesta = HttpResponse(content_type="text/csv; charset=utf-8")
    respuesta["Content-Disposition"] = f'attachment; filename="plantilla-{tipo}.csv"'
    csv.writer(respuesta, delimiter=";").writerow(ValidadorCarga.cabecera(tipo))
    return respuesta
