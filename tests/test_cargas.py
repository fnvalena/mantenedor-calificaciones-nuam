import os
import time
from decimal import Decimal
from uuid import uuid4

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from auditoria.models import RegistroLog
from calificaciones.models import Calificacion, CalificacionFactor
from cargas import repositorio_mongo
from cargas.models import CargaMasiva

pytestmark = pytest.mark.django_db


@pytest.fixture
def flujo(client, corredores, datos_evento, monkeypatch):
    usuario, otro = corredores
    client.force_login(usuario)
    if os.environ.get("NUAM_TEST_MONGO_URI"):
        monkeypatch.setenv("MONGODB_URI", os.environ["NUAM_TEST_MONGO_URI"])
        monkeypatch.setenv("MONGODB_DB", "test_cargas_" + uuid4().hex)
        repositorio_mongo.coleccion.cache_clear()
    else:
        documentos = {}

        class Coleccion:
            def insert_one(self, doc):
                documentos[doc["_id"]] = doc

            def find_one(self, filtro):
                return documentos.get(filtro["_id"])

        monkeypatch.setattr(repositorio_mongo, "coleccion", lambda: Coleccion())

    def subir(valores, tipo="factores"):
        prefijo = "factor" if tipo == "factores" else "monto"
        lineas = [
            f"mercado;instrumento;ejercicio;fecha_pago;secuencia_evento;{prefijo}_8;{prefijo}_9"
        ]
        for i, (a, b) in enumerate(valores, 10001):
            lineas.append(f"Acciones;NUAM;2026;2026-11-19;{i};{a};{b}")
        archivo = SimpleUploadedFile("prueba.csv", "\n".join(lineas).encode())
        return client.post(reverse("cargas:subir"), {"archivo": archivo, "tipo": tipo})

    yield subir, otro
    if os.environ.get("NUAM_TEST_MONGO_URI"):
        coleccion = repositorio_mongo.coleccion()
        coleccion.database.client.drop_database(coleccion.database.name)
        coleccion.database.client.close()
        repositorio_mongo.coleccion.cache_clear()


def confirmar(client, carga):
    return client.post(reverse("cargas:confirmar", args=[carga.pk]))


def test_pi01_previa_confirmacion_y_reintento(client, flujo):
    subir, _ = flujo
    carga = subir([(4, 6)] * 3, "montos").context["carga"]
    assert not Calificacion.objects.exists()
    for _ in range(2):
        assert confirmar(client, carga).status_code == 302
    assert Calificacion.objects.filter(carga=carga).count() == 3
    assert CalificacionFactor.objects.filter(factor=Decimal("0.4")).count() == 3
    assert RegistroLog.objects.filter(carga=carga, accion="INGRESO").count() == 3


@pytest.mark.parametrize(
    "tipo,filas",
    [
        ("montos", [(1, 2), (0, 0), (3, 2)]),
        ("factores", [(0, 1), ("1.1", 0)]),
    ],
    ids=["PI-02", "PI-04"],
)
def test_rechazo_total(flujo, tipo, filas):
    subir, _ = flujo
    assert "Fila 2" in subir(filas, tipo).context["error"]
    assert not Calificacion.objects.exists()
    assert not RegistroLog.objects.exists()


def test_pi03_actualizacion(client, flujo):
    subir, _ = flujo
    for valor in ("0.40", "0.45"):
        confirmar(client, subir([(valor, 0)]).context["carga"])
    assert Calificacion.objects.count() == 1
    assert CalificacionFactor.objects.get(num_columna=8).factor == Decimal("0.45")
    evento = RegistroLog.objects.get(accion="MODIFICACION")
    assert Decimal(evento.antes["factores"][0]["factor"]) == Decimal("0.40")


def test_pi05_aislamiento(client, flujo):
    subir, otro = flujo
    carga = subir([(1, 0)]).context["carga"]
    client.force_login(otro)
    assert confirmar(client, carga).status_code == 404
    client.logout()
    assert "login" in confirmar(client, carga).url
    assert not Calificacion.objects.exists()


def test_original_alterado(client, flujo):
    subir, _ = flujo
    carga = subir([(1, 0)]).context["carga"]
    carga.hash_sha256 = "0" * 64
    carga.save()
    confirmar(client, carga)
    assert not Calificacion.objects.exists()


def test_pr01_cinco_mil(client, flujo):
    subir, _ = flujo
    inicio = time.perf_counter()
    carga = subir([("0.4", "0.6")] * 5000).context["carga"]
    confirmar(client, carga)
    duracion = time.perf_counter() - inicio
    assert Calificacion.objects.filter(carga=carga).count() == 5000
    print(f"PR-01, subida y confirmación: {duracion:.3f} s")
    assert duracion < 5
