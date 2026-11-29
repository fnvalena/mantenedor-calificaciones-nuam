import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import DatabaseError, transaction
from django.urls import reverse

from auditoria.models import RegistroLog
from cuentas.models import Corredor
from servicios.auditoria import registrar_cambio
from servicios.calificaciones import ServicioCalificaciones

pytestmark = pytest.mark.django_db


@pytest.fixture
def administrador(db):
    grupo = Group.objects.get(name="administrador")
    u = get_user_model().objects.create_user(
        username="admin_prueba",
        email="admin_prueba@example.com",
        password="ClaveSegura-2026!",
    )
    u.groups.add(grupo)
    return u


def test_anonimo_redirige_al_login(client):
    for ruta in ("auditoria:consultar_log", "auditoria:consultar_seguridad"):
        assert client.get(reverse(ruta)).url.startswith(reverse("login"))


def test_corredor_solo_ve_sus_propios_registros(client, corredores):
    corredor_a, corredor_b = corredores
    registrar_cambio(
        usuario=corredor_a,
        corredor_id=corredor_a.corredor_id,
        registro_id=1,
        accion="INGRESO",
        antes=None,
        despues={},
    )
    registrar_cambio(
        usuario=corredor_b,
        corredor_id=corredor_b.corredor_id,
        registro_id=2,
        accion="INGRESO",
        antes=None,
        despues={},
    )

    client.force_login(corredor_a)
    respuesta = client.get("/auditoria/log/")

    assert respuesta.status_code == 200
    contenido = respuesta.content.decode()
    assert corredor_a.username in contenido
    assert corredor_b.username not in contenido


def test_operadores_del_mismo_corredor_ven_el_log_compartido(
    client, operadores_mismo_corredor
):
    operador_1, operador_2 = operadores_mismo_corredor
    registrar_cambio(
        usuario=operador_1,
        corredor_id=operador_1.corredor_id,
        registro_id=1,
        accion="INGRESO",
        antes=None,
        despues={},
    )
    registrar_cambio(
        usuario=operador_2,
        corredor_id=operador_2.corredor_id,
        registro_id=2,
        accion="INGRESO",
        antes=None,
        despues={},
    )

    client.force_login(operador_1)
    respuesta = client.get("/auditoria/log/")

    assert respuesta.status_code == 200
    contenido = respuesta.content.decode()
    assert operador_1.username in contenido
    assert operador_2.username in contenido


def test_administrador_no_accede_al_log_de_calificaciones(client, administrador):
    client.force_login(administrador)
    assert client.get("/auditoria/log/").status_code == 403


def test_corredor_no_accede_al_log_de_seguridad(client, corredores):
    client.force_login(corredores[0])
    assert client.get("/auditoria/seguridad/").status_code == 403


def test_administrador_accede_al_log_de_seguridad(client, administrador):
    client.force_login(administrador)
    assert client.get("/auditoria/seguridad/").status_code == 200


def test_menu_de_auditoria_segun_perfil(client, corredores, administrador):
    enlace_log = reverse("auditoria:consultar_log").encode()
    enlace_seguridad = reverse("auditoria:consultar_seguridad").encode()

    client.force_login(corredores[0])
    inicio = client.get(reverse("cuentas:inicio")).content
    assert enlace_log in inicio
    assert enlace_seguridad not in inicio

    client.force_login(administrador)
    inicio = client.get(reverse("cuentas:inicio")).content
    assert enlace_log not in inicio
    assert enlace_seguridad in inicio


@pytest.mark.parametrize(
    "condicion",
    ("sin_entidad", "sin_rol", "entidad_inactiva", "rol_mixto", "superusuario"),
)
def test_solo_operadores_elegibles_consultan_el_log(client, corredores, condicion):
    operador = corredores[0]
    if condicion == "sin_entidad":
        operador.corredor = None
        operador.save(update_fields=["corredor"])
    elif condicion == "sin_rol":
        operador.groups.clear()
    elif condicion == "entidad_inactiva":
        operador.corredor.activo = False
        operador.corredor.save(update_fields=["activo"])
    elif condicion == "rol_mixto":
        operador.groups.add(Group.objects.get(name="administrador"))
    elif condicion == "superusuario":
        operador.is_superuser = True
        operador.save(update_fields=["is_superuser"])

    client.force_login(operador)
    log = reverse("auditoria:consultar_log")
    assert client.get(log).status_code == 403
    assert log.encode() not in client.get(reverse("cuentas:inicio")).content


def test_eventos_sin_corredora_quedan_fuera_del_listado(client, corredores):
    operador = corredores[0]
    RegistroLog.objects.create(
        usuario=operador, registro_id=10, accion="INGRESO", forma="MANUAL"
    )
    client.force_login(operador)
    respuesta = client.get(reverse("auditoria:consultar_log"))
    assert respuesta.status_code == 200
    assert list(respuesta.context["pagina"]) == []


def test_filtro_por_accion(client, corredores):
    corredor_a, _ = corredores
    registrar_cambio(
        usuario=corredor_a,
        corredor_id=corredor_a.corredor_id,
        registro_id=1,
        accion="INGRESO",
        antes=None,
        despues={},
    )
    registrar_cambio(
        usuario=corredor_a,
        corredor_id=corredor_a.corredor_id,
        registro_id=1,
        accion="ELIMINACION",
        antes={},
        despues=None,
    )

    client.force_login(corredor_a)
    respuesta = client.get("/auditoria/log/", {"accion": "ELIMINACION"})

    assert respuesta.status_code == 200
    registros = list(respuesta.context["pagina"].object_list)
    assert len(registros) == 1
    assert registros[0].accion == "ELIMINACION"


def test_reasignar_operador_preserva_historial_manual(
    client, operadores_mismo_corredor, administrador, datos_evento
):
    operador_a1, operador_a2 = operadores_mismo_corredor
    corredora_b = Corredor.objects.create(rut="76333444-5", razon_social="Corredora B")
    grupo = Group.objects.get(name="corredor")
    operador_b1 = get_user_model().objects.create_user(
        username="operador_b1", email="operador_b1@example.com", corredor=corredora_b
    )
    operador_b1.groups.add(grupo)

    registro = ServicioCalificaciones.guardar(
        operador_a1, datos_evento, modo="factores", factores={8: "0.40"}
    )
    ServicioCalificaciones.guardar(
        operador_a1, datos_evento, modo="factores", factores={8: "0.45"}, pk=registro.pk
    )
    ServicioCalificaciones.eliminar(operador_a1, registro.pk)
    historial = RegistroLog.objects.filter(
        usuario=operador_a1, corredor_id=operador_a1.corredor_id
    )
    eventos_a = set(historial.values_list("id", flat=True))
    assert len(eventos_a) == 3

    def ids_visibles(operador):
        client.force_login(operador)
        respuesta = client.get("/auditoria/log/")
        assert respuesta.status_code == 200
        return {evento.pk for evento in respuesta.context["pagina"]}

    assert ids_visibles(operador_a2) == eventos_a
    assert ids_visibles(operador_b1) == set()

    client.force_login(administrador)
    respuesta = client.post(
        reverse("cuentas:cambiar_rol_usuario", args=[operador_a1.pk]),
        {"rol": grupo.pk, "corredor": corredora_b.pk},
    )
    assert respuesta.status_code == 302
    operador_a1.refresh_from_db()
    assert operador_a1.corredor_id == corredora_b.pk

    assert ids_visibles(operador_a2) == eventos_a
    assert ids_visibles(operador_b1) == set()
    assert ids_visibles(operador_a1) == set()

    nuevo = ServicioCalificaciones.guardar(
        operador_a1, datos_evento, modo="factores", factores={8: "0.50"}
    )
    evento_b = RegistroLog.objects.get(registro_id=nuevo.pk)
    assert ids_visibles(operador_b1) == {evento_b.pk}
    assert ids_visibles(operador_a2) == eventos_a


def test_registrolog_no_se_puede_editar_ni_borrar(corredores):
    operador_a, operador_b = corredores
    fila = RegistroLog.objects.create(
        usuario=operador_a,
        corredor_id=operador_a.corredor_id,
        registro_id=1,
        accion="INGRESO",
        forma="MANUAL",
    )

    with pytest.raises(DatabaseError), transaction.atomic():
        RegistroLog.objects.filter(pk=fila.pk).update(
            corredor_id=operador_b.corredor_id
        )

    with pytest.raises(DatabaseError), transaction.atomic():
        fila.delete()


# --- Rama 2: detalle del movimiento (feat/02-detalle-auditoria-maricel) ---


def test_detalle_muestra_el_cambio_de_un_factor(client, operadores_mismo_corredor, datos_evento):
    operador_1, _ = operadores_mismo_corredor
    registro = ServicioCalificaciones.guardar(
        operador_1, datos_evento, modo="factores", factores={8: "0.40"}
    )
    ServicioCalificaciones.guardar(
        operador_1, datos_evento, modo="factores", factores={8: "0.45"}, pk=registro.pk
    )
    evento = RegistroLog.objects.get(registro_id=registro.pk, accion="MODIFICACION")

    client.force_login(operador_1)
    respuesta = client.get(reverse("auditoria:ver_detalle", args=[evento.pk]))

    assert respuesta.status_code == 200
    contenido = respuesta.content.decode()
    assert "0.40000000" in contenido
    assert "0.45000000" in contenido


def test_detalle_de_eliminacion_conserva_los_ultimos_valores(
    client, operadores_mismo_corredor, datos_evento
):
    operador_1, _ = operadores_mismo_corredor
    registro = ServicioCalificaciones.guardar(
        operador_1, datos_evento, modo="factores", factores={8: "0.45"}
    )
    ServicioCalificaciones.eliminar(operador_1, registro.pk)
    evento = RegistroLog.objects.get(registro_id=registro.pk, accion="ELIMINACION")

    client.force_login(operador_1)
    respuesta = client.get(reverse("auditoria:ver_detalle", args=[evento.pk]))

    assert respuesta.status_code == 200
    contenido = respuesta.content.decode()
    assert "0.45000000" in contenido


def test_detalle_distingue_un_campo_vacio_de_un_cero(client, corredores):
    operador, _ = corredores
    evento = registrar_cambio(
        usuario=operador,
        corredor_id=operador.corredor_id,
        registro_id=1,
        accion="INGRESO",
        antes=None,
        despues={
            "id": 1,
            "valor_historico": "0.0000",
            "factores": [{"columna": 8, "factor": "0.10000000", "monto": "0.0000"}],
        },
    )

    client.force_login(operador)
    respuesta = client.get(reverse("auditoria:ver_detalle", args=[evento.pk]))

    assert respuesta.status_code == 200
    contexto = {f["etiqueta"]: f for f in respuesta.context["detalle"]["campos"]}
    assert contexto["Valor histórico"]["despues"] == "0.0000"
    assert contexto["Valor histórico"]["despues_ausente"] is False
    assert contexto["Factor de actualización"]["despues_ausente"] is True

    fila_factor = respuesta.context["detalle"]["factores"][0]
    assert fila_factor["monto_despues"] == "0.0000"
    assert fila_factor["despues_ausente"] is False


def test_operador_de_otra_corredora_recibe_404_en_el_detalle(client, corredores):
    corredor_a, corredor_b = corredores
    evento = registrar_cambio(
        usuario=corredor_a,
        corredor_id=corredor_a.corredor_id,
        registro_id=1,
        accion="INGRESO",
        antes=None,
        despues={},
    )

    client.force_login(corredor_b)
    respuesta = client.get(reverse("auditoria:ver_detalle", args=[evento.pk]))

    assert respuesta.status_code == 404


def test_administrador_recibe_403_en_el_detalle(client, corredores, administrador):
    evento = registrar_cambio(
        usuario=corredores[0],
        corredor_id=corredores[0].corredor_id,
        registro_id=1,
        accion="INGRESO",
        antes=None,
        despues={},
    )

    client.force_login(administrador)
    respuesta = client.get(reverse("auditoria:ver_detalle", args=[evento.pk]))

    assert respuesta.status_code == 403


def test_anonimo_redirige_al_login_en_el_detalle(client, corredores):
    evento = registrar_cambio(
        usuario=corredores[0],
        corredor_id=corredores[0].corredor_id,
        registro_id=1,
        accion="INGRESO",
        antes=None,
        despues={},
    )

    respuesta = client.get(reverse("auditoria:ver_detalle", args=[evento.pk]))

    assert respuesta.url.startswith(reverse("login"))


def test_el_listado_enlaza_al_detalle_de_cada_movimiento(client, corredores):
    corredor_a, _ = corredores
    evento = registrar_cambio(
        usuario=corredor_a,
        corredor_id=corredor_a.corredor_id,
        registro_id=1,
        accion="INGRESO",
        antes=None,
        despues={},
    )

    client.force_login(corredor_a)
    respuesta = client.get(reverse("auditoria:consultar_log"))

    assert reverse("auditoria:ver_detalle", args=[evento.pk]).encode() in respuesta.content
