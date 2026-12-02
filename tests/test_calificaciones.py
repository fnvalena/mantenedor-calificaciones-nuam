from decimal import Decimal
from unittest.mock import patch

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.http import Http404

from auditoria.models import RegistroLog
from calificaciones.models import Calificacion, CalificacionFactor
from servicios.calificaciones import ServicioCalificaciones as S

pytestmark = pytest.mark.django_db


def crear(usuario, datos):
    return S.guardar(usuario, datos, modo="montos", montos={8: "400000", 9: "600000"})


def test_guardar_modificar_eliminar_con_log(corredores, datos_evento):
    a = corredores[0]
    registro = crear(a, datos_evento)
    pk = registro.pk
    assert registro.factores.get(num_columna=8).factor == Decimal("0.40000000")
    assert registro.factores.count() == 30
    crear_log = RegistroLog.objects.get(accion="INGRESO")
    assert crear_log.antes is None
    S.guardar(a, datos_evento, modo="factores", factores={8: "0.45", 9: "0.55"}, pk=pk)
    log = RegistroLog.objects.get(accion="MODIFICACION")
    assert log.antes["factores"][0]["factor"] == "0.40000000"
    assert log.despues["factores"][0]["factor"] == "0.45000000"
    S.eliminar(a, pk)
    assert not Calificacion.objects.filter(pk=pk).exists()
    assert not CalificacionFactor.objects.filter(calificacion_id=pk).exists()
    assert RegistroLog.objects.get(accion="ELIMINACION").despues is None
    assert RegistroLog.objects.filter(registro_id=pk).count() == 3


def test_aislamiento_real_y_bolsa_solo_lectura(client, corredores, datos_evento):
    a, b = corredores
    ajena = crear(b, datos_evento)
    bolsa = Calificacion.objects.create(**datos_evento, corredor=None, origen="SISTEMA")
    assert list(S.buscar(a)) == [bolsa]
    client.force_login(a)
    for registro in (ajena, bolsa):
        for accion in ("editar", "eliminar"):
            assert (
                client.get(f"/calificaciones/{registro.pk}/{accion}/").status_code
                == 404
            )
            assert (
                client.post(f"/calificaciones/{registro.pk}/{accion}/", {}).status_code
                == 404
            )
    with pytest.raises(Http404):
        S.eliminar(a, ajena.pk)
    propia = crear(a, datos_evento)
    assert list(S.buscar(a)) == [propia]
    assert Calificacion.objects.get(pk=bolsa.pk).corredor_id is None
    S.eliminar(a, propia.pk)
    assert list(S.buscar(a)) == [bolsa]


def test_operadores_del_mismo_corredor_comparten_calificaciones(
    client, operadores_mismo_corredor, datos_evento
):
    """Corrige la observación del Informe 2: dos operadores (dos Usuario
    distintos) del MISMO corredor deben ver y poder editar la misma
    calificación, no solo la que cada uno ingresó."""
    operador_1, operador_2 = operadores_mismo_corredor
    registro = crear(operador_1, datos_evento)
    assert list(S.buscar(operador_2)) == [registro]
    assert S.propia(operador_2, registro.pk).pk == registro.pk
    S.guardar(
        operador_2,
        datos_evento,
        modo="factores",
        factores={8: "0.5", 9: "0.5"},
        pk=registro.pk,
    )
    registro.refresh_from_db()
    assert registro.factores.get(num_columna=8).factor == Decimal("0.50000000")
    log = RegistroLog.objects.get(accion="MODIFICACION")
    assert log.usuario_id == operador_2.pk


def test_rollback_si_falla_auditoria(corredores, datos_evento):
    with patch(
        "servicios.calificaciones.registrar_cambio",
        side_effect=RuntimeError("fallo simulado"),
    ):
        with pytest.raises(RuntimeError):
            crear(corredores[0], datos_evento)
    assert Calificacion.objects.count() == 0
    assert CalificacionFactor.objects.count() == 0


def test_actualizacion_y_eliminacion_se_deshacen_si_falla_log(corredores, datos_evento):
    a = corredores[0]
    registro = crear(a, datos_evento)
    with patch(
        "servicios.calificaciones.registrar_cambio",
        side_effect=RuntimeError("fallo simulado"),
    ):
        with pytest.raises(RuntimeError):
            S.guardar(
                a, datos_evento, modo="factores", factores={8: "0.9"}, pk=registro.pk
            )
        assert registro.factores.get(num_columna=8).factor == Decimal("0.40000000")
        with pytest.raises(RuntimeError):
            S.eliminar(a, registro.pk)
    assert Calificacion.objects.filter(pk=registro.pk).exists()
    assert RegistroLog.objects.count() == 1


def test_unicidad_y_restricciones_bd(corredores, datos_evento):
    r = crear(corredores[0], datos_evento)
    with pytest.raises(ValidationError):
        crear(corredores[0], datos_evento)
    bolsa = Calificacion.objects.create(**datos_evento, origen="SISTEMA")
    with pytest.raises(IntegrityError), transaction.atomic():
        Calificacion.objects.create(**datos_evento, origen="SISTEMA")
    for columna, monto, factor in [
        (38, None, "0.1"),
        (20, "1", "0.1"),
        (20, None, "1.1"),
    ]:
        with pytest.raises(IntegrityError), transaction.atomic():
            CalificacionFactor.objects.create(
                calificacion=bolsa, num_columna=columna, monto=monto, factor=factor
            )
    assert r.factores.count() == 30


def test_admin_no_consulta_ni_ingresa(client, corredores, datos_evento):
    from django.contrib.auth.models import Group

    a = corredores[0]
    a.groups.set([Group.objects.get(name="administrador")])
    client.force_login(a)
    assert client.get("/calificaciones/").status_code == 403
    assert client.post("/calificaciones/nueva/", {}).status_code == 403
    with pytest.raises(PermissionDenied):
        crear(a, datos_evento)


def test_flujo_previo_guardado_filtros_y_eliminacion(client, corredores, datos_evento):
    client.force_login(corredores[0])
    datos = {
        **datos_evento,
        "instrumento": datos_evento["instrumento"].pk,
        "fecha_pago": "2026-11-19",
        "modo": "montos",
        "numero_dividendo": 0,
        "monto_8": "400000",
        "monto_9": "600000",
        "accion": "calcular",
    }
    previa = client.post("/calificaciones/nueva/", datos)
    assert previa.status_code == 200
    assert not previa.context["form"].errors
    assert not Calificacion.objects.exists()
    datos["accion"] = "grabar"
    assert client.post("/calificaciones/nueva/", datos).status_code == 200
    assert not Calificacion.objects.exists()  # No se puede saltar la vista previa.
    datos["confirmacion"] = previa.context["confirmacion"]
    assert client.post("/calificaciones/nueva/", datos).status_code == 302
    r = Calificacion.objects.get()
    assert (
        client.get("/calificaciones/?ejercicio=2026&origen=MANUAL")
        .context["pagina"]
        .paginator.count
        == 1
    )
    assert (
        client.get("/calificaciones/?ejercicio=2025").context["pagina"].paginator.count
        == 0
    )
    assert client.get(f"/calificaciones/{r.pk}/editar/").status_code == 200
    assert client.get(f"/calificaciones/{r.pk}/eliminar/").status_code == 200
    assert Calificacion.objects.exists()
    assert client.post(f"/calificaciones/{r.pk}/eliminar/").status_code == 302


def test_no_confirma_datos_distintos_a_la_previa(client, corredores, datos_evento):
    client.force_login(corredores[0])
    datos = {
        **datos_evento,
        "instrumento": datos_evento["instrumento"].pk,
        "fecha_pago": "2026-11-19",
        "modo": "factores",
        "numero_dividendo": 0,
        "factor_8": "0.4",
        "accion": "calcular",
    }
    respuesta = client.post("/calificaciones/nueva/", datos)
    datos.update(
        accion="grabar", factor_8="0.5", confirmacion=respuesta.context["confirmacion"]
    )
    assert client.post("/calificaciones/nueva/", datos).context["form"].errors
    assert not Calificacion.objects.exists()


def test_ingreso_separa_datos_evento_y_calculo_sin_guardar(
    client, corredores, datos_evento
):
    client.force_login(corredores[0])
    respuesta = client.get("/calificaciones/nueva/")
    assert respuesta.context["etapa"] == "evento"
    datos = {
        **datos_evento,
        "instrumento": datos_evento["instrumento"].pk,
        "fecha_pago": "2026-11-19",
        "numero_dividendo": 0,
        "modo": "montos",
        "accion": "continuar",
    }
    respuesta = client.post("/calificaciones/nueva/", datos)
    assert not respuesta.context["form"].errors
    assert respuesta.context["etapa"] == "factores"
    assert respuesta.context["vista_previa"] is None
    assert not Calificacion.objects.exists()


def test_filtros_por_columna_se_aplican_en_servidor(client, corredores, datos_evento):
    crear(corredores[0], datos_evento)
    crear(corredores[1], datos_evento)
    client.force_login(corredores[0])
    respuesta = client.get(
        "/calificaciones/",
        {
            "col_instrumento": "NUAM",
            "col_factor_8": "0.4",
            "col_factor_9": "0.6",
            "origen": "CORREDOR",
        },
    )
    assert respuesta.context["pagina"].paginator.count == 1
    assert (
        client.get("/calificaciones/", {"col_instrumento": "NOEXISTE"})
        .context["pagina"]
        .paginator.count
        == 0
    )
    respuesta = client.get("/calificaciones/", {"col_fecha_pago": "fecha inválida"})
    assert respuesta.context["form"].errors
    assert respuesta.context["pagina"].paginator.count == 0


def test_reingresar_evento_preserva_historial_anterior(corredores, datos_evento):
    operador = corredores[0]
    anterior = crear(operador, datos_evento)
    S.eliminar(operador, anterior.pk)
    nuevo = S.guardar(operador, datos_evento, modo="factores", factores={8: "0.7"})

    assert nuevo.pk != anterior.pk
    assert list(S.buscar(operador)) == [nuevo]
    baja = RegistroLog.objects.get(registro_id=anterior.pk, accion="ELIMINACION")
    assert baja.corredor_id == operador.corredor_id
    factores = {f["columna"]: f["factor"] for f in baja.antes["factores"]}
    assert Decimal(factores[8]) == Decimal("0.40000000")
    assert baja.despues is None
    assert RegistroLog.objects.filter(registro_id=nuevo.pk, accion="INGRESO").exists()


def test_reparto_exacto_y_rechazo_de_exceso_directo(corredores, datos_evento):
    from servicios.calculo import ErrorCalculo

    operador = corredores[0]
    montos = {columna: "1" for columna in range(8, 14)}
    registro = S.guardar(operador, datos_evento, modo="montos", montos=montos)
    factores = dict(registro.factores.values_list("num_columna", "factor"))
    assert sum(factores.values()) == Decimal("1.00000000")

    factores[8] += Decimal("0.00000001")
    with pytest.raises(ErrorCalculo, match="suma"):
        S.guardar(
            operador, datos_evento, modo="factores", factores=factores, pk=registro.pk
        )
    assert RegistroLog.objects.filter(registro_id=registro.pk).count() == 1
    assert registro.factores.get(num_columna=8).monto == Decimal("1")
