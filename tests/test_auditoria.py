import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import DatabaseError, transaction

from auditoria.models import RegistroLog
from servicios.auditoria import registrar_cambio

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
    assert client.get("/auditoria/log/").status_code == 302


def test_corredor_solo_ve_sus_propios_registros(client, corredores):
    corredor_a, corredor_b = corredores
    registrar_cambio(
        usuario=corredor_a, registro_id=1, accion="INGRESO", antes=None, despues={}
    )
    registrar_cambio(
        usuario=corredor_b, registro_id=2, accion="INGRESO", antes=None, despues={}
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
        usuario=operador_1, registro_id=1, accion="INGRESO", antes=None, despues={}
    )
    registrar_cambio(
        usuario=operador_2, registro_id=2, accion="INGRESO", antes=None, despues={}
    )

    client.force_login(operador_1)
    respuesta = client.get("/auditoria/log/")

    assert respuesta.status_code == 200
    contenido = respuesta.content.decode()
    assert operador_1.username in contenido
    assert operador_2.username in contenido


def test_administrador_ve_todos_los_registros(client, corredores, administrador):
    corredor_a, corredor_b = corredores
    registrar_cambio(
        usuario=corredor_a, registro_id=1, accion="INGRESO", antes=None, despues={}
    )
    registrar_cambio(
        usuario=corredor_b, registro_id=2, accion="MODIFICACION", antes={}, despues={}
    )

    client.force_login(administrador)
    respuesta = client.get("/auditoria/log/")

    assert respuesta.status_code == 200
    contenido = respuesta.content.decode()
    assert corredor_a.username in contenido
    assert corredor_b.username in contenido


def test_corredor_no_accede_al_log_de_seguridad(client, corredores):
    client.force_login(corredores[0])
    assert client.get("/auditoria/seguridad/").status_code == 403


def test_administrador_accede_al_log_de_seguridad(client, administrador):
    client.force_login(administrador)
    assert client.get("/auditoria/seguridad/").status_code == 200


def test_filtro_por_accion(client, corredores, administrador):
    corredor_a, _ = corredores
    registrar_cambio(
        usuario=corredor_a, registro_id=1, accion="INGRESO", antes=None, despues={}
    )
    registrar_cambio(
        usuario=corredor_a, registro_id=1, accion="ELIMINACION", antes={}, despues=None
    )

    client.force_login(administrador)
    respuesta = client.get("/auditoria/log/", {"accion": "ELIMINACION"})

    assert respuesta.status_code == 200
    registros = list(respuesta.context["pagina"].object_list)
    assert len(registros) == 1
    assert registros[0].accion == "ELIMINACION"


def test_registrolog_no_se_puede_editar_ni_borrar(administrador):
    fila = RegistroLog.objects.create(
        usuario=administrador, registro_id=1, accion="INGRESO", forma="MANUAL"
    )

    with pytest.raises(DatabaseError), transaction.atomic():
        RegistroLog.objects.filter(pk=fila.pk).update(accion="ELIMINACION")

    with pytest.raises(DatabaseError), transaction.atomic():
        fila.delete()