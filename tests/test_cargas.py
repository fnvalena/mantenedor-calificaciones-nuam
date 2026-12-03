import os
import time
from contextlib import contextmanager
from decimal import Decimal
from functools import wraps
from uuid import uuid4

import pytest
from django.core.files.uploadedfile import InMemoryUploadedFile, SimpleUploadedFile
from django.urls import reverse
from pymongo.errors import AutoReconnect

from auditoria.models import RegistroLog
from calificaciones.models import Calificacion, CalificacionFactor
from cargas import repositorio_mongo
from cargas.models import CargaMasiva
from servicios.validacion import ValidadorCarga

pytestmark = pytest.mark.django_db


@pytest.fixture
def flujo(client, corredores, datos_evento, monkeypatch):
    usuario, otro = corredores
    client.force_login(usuario)
    if os.environ.get("NUAM_TEST_MONGO_URI"):
        monkeypatch.setenv("MONGODB_URI", os.environ["NUAM_TEST_MONGO_URI"])
        monkeypatch.setenv("MONGODB_DB", "test_cargas_" + uuid4().hex[:20])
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
        lineas = [";".join(ValidadorCarga.cabecera(tipo))]
        for i, valores_fila in enumerate(valores, 10001):
            fila = ["AC", "NUAM", "2026", "19-11-2026", str(i), "", ""] + [""] * 31
            fila[7 : 7 + len(valores_fila)] = map(str, valores_fila)
            lineas.append(";".join(fila))
        archivo = SimpleUploadedFile("prueba.csv", "\n".join(lineas).encode())
        return client.post(reverse("cargas:subir"), {"archivo": archivo, "tipo": tipo})

    yield subir, otro
    if os.environ.get("NUAM_TEST_MONGO_URI"):
        coleccion = repositorio_mongo.coleccion()
        coleccion.database.client.drop_database(coleccion.database.name)
        coleccion.database.client.close()
        repositorio_mongo.coleccion.cache_clear()


@pytest.fixture
def flujo_compartido(client, operadores_mismo_corredor, datos_evento, monkeypatch):
    """Como `flujo`, pero el que sube el archivo y el "otro" pertenecen al
    MISMO corredor: sirve para probar que la carga queda visible para
    ambos, no solo para quien la subió."""
    operador_1, operador_2 = operadores_mismo_corredor
    client.force_login(operador_1)
    documentos = {}

    class Coleccion:
        def insert_one(self, doc):
            documentos[doc["_id"]] = doc

        def find_one(self, filtro):
            return documentos.get(filtro["_id"])

    monkeypatch.setattr(repositorio_mongo, "coleccion", lambda: Coleccion())

    def subir(valores, tipo="factores"):
        lineas = [";".join(ValidadorCarga.cabecera(tipo))]
        for i, valores_fila in enumerate(valores, 10001):
            fila = ["AC", "NUAM", "2026", "19-11-2026", str(i), "", ""] + [""] * 31
            fila[7 : 7 + len(valores_fila)] = map(str, valores_fila)
            lineas.append(";".join(fila))
        archivo = SimpleUploadedFile("prueba.csv", "\n".join(lineas).encode())
        return client.post(reverse("cargas:subir"), {"archivo": archivo, "tipo": tipo})

    yield subir, operador_2


def test_operadores_mismo_corredor_ven_calificaciones_de_carga_del_otro(
    client, flujo_compartido
):
    """Corrige la observación del Informe 2 también para la carga masiva:
    la calificación cargada por un operador queda visible para el otro
    operador de su mismo corredor."""
    subir, operador_2 = flujo_compartido
    carga = subir([(1, 0)]).context["carga"]
    assert confirmar(client, carga).status_code == 302
    registro = Calificacion.objects.get(carga=carga)
    assert registro.corredor_id == operador_2.corredor_id
    client.force_login(operador_2)
    respuesta = client.get("/calificaciones/", {"origen": "CORREDOR"})
    assert respuesta.context["pagina"].paginator.count == 1
    evento = RegistroLog.objects.get(carga=carga)
    assert evento.corredor_id == operador_2.corredor_id
    assert evento.usuario_id == carga.usuario_id
    assert evento.usuario_id != operador_2.pk

    respuesta = client.get(reverse("auditoria:consultar_log"))
    assert list(respuesta.context["pagina"]) == [evento]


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
    registro = Calificacion.objects.get()
    ingreso = RegistroLog.objects.get(accion="INGRESO")
    evento = RegistroLog.objects.get(accion="MODIFICACION")
    for movimiento in (ingreso, evento):
        assert movimiento.corredor_id == registro.corredor_id
        assert movimiento.usuario_id == movimiento.carga.usuario_id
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


def test_confirmacion_recupera_original_tras_desconexion(client, flujo, monkeypatch):
    subir, _ = flujo
    carga = subir([("0.4", "0.6")]).context["carga"]

    def desconectado(*args):
        raise AutoReconnect("Interrupción de lectura simulada")

    with monkeypatch.context() as parche:
        parche.setattr(repositorio_mongo, "recuperar", desconectado)
        assert confirmar(client, carga).status_code == 302
    carga.refresh_from_db()
    assert carga.filas_ok == 0
    assert not Calificacion.objects.exists()
    assert not CalificacionFactor.objects.exists()
    assert not RegistroLog.objects.exists()

    for _ in range(2):
        assert confirmar(client, carga).status_code == 302
    carga.refresh_from_db()
    registro = Calificacion.objects.get(carga=carga)
    evento = RegistroLog.objects.get(carga=carga)
    assert carga.filas_ok == 1
    assert evento.accion == "INGRESO"
    assert evento.registro_id == registro.pk
    assert evento.usuario_id == carga.usuario_id


@contextmanager
def medir_previa(monkeypatch):
    tiempos = {}

    def medir(nombre, funcion):
        @wraps(funcion)
        def cronometrar(*args, **kwargs):
            inicio = time.perf_counter()
            resultado = funcion(*args, **kwargs)
            tiempos[nombre] = tiempos.get(nombre, 0) + time.perf_counter() - inicio
            return resultado

        return cronometrar

    with monkeypatch.context() as parche:
        parche.setattr(
            InMemoryUploadedFile,
            "read",
            medir("lectura", lambda archivo, *args: archivo.file.read(*args)),
        )
        parche.setattr(
            ValidadorCarga,
            "leer",
            staticmethod(medir("validacion", ValidadorCarga.leer)),
        )
        parche.setattr(
            CargaMasiva.objects,
            "create",
            medir("registro_sql", CargaMasiva.objects.create),
        )
        parche.setattr(
            repositorio_mongo,
            "guardar",
            medir("original_mongo", repositorio_mongo.guardar),
        )
        yield tiempos


def test_pr01_cinco_mil(client, flujo, monkeypatch):
    subir, _ = flujo
    inicio = time.perf_counter()
    with medir_previa(monkeypatch) as etapas:
        carga = subir([("0.4", "0.6")] * 5000).context["carga"]
    fin_previa = time.perf_counter()
    confirmar(client, carga)
    duracion = time.perf_counter() - inicio
    assert Calificacion.objects.filter(carga=carga).count() == 5000
    print(
        f"PR-01: previa {fin_previa - inicio:.3f} s; confirmación {duracion - (fin_previa - inicio):.3f} s; total {duracion:.3f} s"
    )
    assert set(etapas) == {"lectura", "validacion", "registro_sql", "original_mongo"}
    etapas["otros"] = fin_previa - inicio - sum(etapas.values())
    print("Etapas (s):", " ".join(f"{nombre}={t:.6f}" for nombre, t in etapas.items()))
    assert duracion < 5


def test_actualizar_montos_conserva_factor_20(client, flujo):
    subir, _ = flujo
    confirmar(client, subir([["0.4", "0.6"] + [""] * 10 + ["0.25"]]).context["carga"])
    confirmar(client, subir([(45, 55)], "montos").context["carga"])
    factores = dict(CalificacionFactor.objects.values_list("num_columna", "factor"))
    assert factores == {8: Decimal("0.45"), 9: Decimal("0.55"), 20: Decimal("0.25")}
    log = RegistroLog.objects.get(accion="MODIFICACION")
    for foto in (log.antes, log.despues):
        assert any(
            f["columna"] == 20 and Decimal(f["factor"]) == Decimal("0.25")
            for f in foto["factores"]
        )


def test_tope_de_filas(flujo):
    subir, _ = flujo
    assert subir([(1, 0)] * 20000).context["total"] == 20000
    assert "20.000" in subir([(1, 0)] * 20001).context["error"]
    assert CargaMasiva.objects.count() == 1
    assert not Calificacion.objects.exists()


def test_mongo_no_deja_referencia_huerfana(flujo, monkeypatch):
    subir, _ = flujo

    def fallo(*args):
        raise AutoReconnect("fallo simulado")

    monkeypatch.setattr(repositorio_mongo, "guardar", fallo)
    assert "MongoDB" in subir([(1, 0)]).context["error"]
    assert not CargaMasiva.objects.exists()
    assert not RegistroLog.objects.exists()


def test_rechaza_formato_reducido(client, flujo):
    archivo = SimpleUploadedFile(
        "c.csv", b"mercado;instrumento;ejercicio;fecha_pago;secuencia_evento;factor_8\n"
    )
    respuesta = client.post(
        reverse("cargas:subir"), {"archivo": archivo, "tipo": "factores"}
    )
    assert "38" in respuesta.context["error"]
    assert not CargaMasiva.objects.exists()
    for tipo in ("factores", "montos"):
        plantilla = client.get(reverse("cargas:plantilla", args=[tipo]))
        assert len(plantilla.content.decode().strip().split(";")) == 38
