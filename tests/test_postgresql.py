"""Comprobaciones que requieren el motor PostgreSQL real."""

import os
import queue
import threading
import time
from decimal import Decimal
from unittest.mock import patch

import psycopg
import pytest
from django.contrib.auth import get_user_model
from django.db import close_old_connections, connection

from auditoria.models import RegistroLog
from servicios.calificaciones import ServicioCalificaciones as S

pytestmark = [
    pytest.mark.django_db(transaction=True),
    pytest.mark.skipif(
        connection.vendor != "postgresql", reason="Requiere PostgreSQL real"
    ),
]


def test_precision_numeric_real():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT column_name, numeric_precision, numeric_scale
            FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'calificacion_factor'
                AND column_name IN ('monto', 'factor')
        """)
        columnas = {n: (p, s) for n, p, s in cursor.fetchall()}
    assert columnas == {"monto": (18, 4), "factor": (9, 8)}


def test_rol_ejecucion_no_puede_alterar_logs():
    clave = os.environ.get("NUAM_PG_RUNTIME_PASSWORD")
    if not clave:
        pytest.skip("Configura el rol local con scripts/postgres_local.ps1 -Pruebas")
    with connection.cursor() as cursor:
        cursor.execute("GRANT USAGE ON SCHEMA public TO nuam_app")
        cursor.execute(
            "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO nuam_app"
        )
        cursor.execute(
            "GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO nuam_app"
        )
        cursor.execute(
            "REVOKE UPDATE, DELETE, TRUNCATE ON log_auditoria, log_seguridad FROM nuam_app"
        )
    config = connection.settings_dict
    with psycopg.connect(
        host=config["HOST"],
        port=config["PORT"],
        dbname=config["NAME"],
        user="nuam_app",
        password=clave,
        sslmode=config["OPTIONS"].get("sslmode", "disable"),
    ) as runtime:
        assert runtime.execute(
            "SELECT rolsuper, rolcreatedb, rolcreaterole FROM pg_roles WHERE rolname=current_user"
        ).fetchone() == (False, False, False)
        assert runtime.execute(
            "SELECT pg_get_userbyid(relowner) <> current_user FROM pg_class WHERE relname='log_seguridad'"
        ).fetchone()[0]
        runtime.execute("INSERT INTO mercado (nombre) VALUES ('Prueba permisos')")
        runtime.execute(
            "UPDATE mercado SET nombre='Prueba permisos actualizada' WHERE nombre='Prueba permisos'"
        )
        runtime.execute(
            "DELETE FROM mercado WHERE nombre='Prueba permisos actualizada'"
        )
        runtime.execute(
            "INSERT INTO log_seguridad (usuario_ingresado, evento, ip, detalle, fecha_hora) VALUES ('', 'LOGIN_FALLIDO', '127.0.0.1', '{}', CURRENT_TIMESTAMP)"
        )
        for consulta in (
            "UPDATE log_seguridad SET evento='LOGIN_OK'",
            "DELETE FROM log_seguridad",
            "TRUNCATE log_seguridad",
            "UPDATE log_auditoria SET forma='CARGA'",
            "DELETE FROM log_auditoria",
            "TRUNCATE log_auditoria",
            "ALTER TABLE log_seguridad DISABLE TRIGGER ALL",
        ):
            with (
                pytest.raises(psycopg.errors.InsufficientPrivilege),
                runtime.transaction(),
            ):
                runtime.execute(consulta)
        runtime.rollback()


@pytest.mark.parametrize(
    "usar_colega", [False, True], ids=["mismo-operador", "dos-operadores"]
)
def test_escrituras_concurrentes_se_serializan_y_preservan_auditoria(
    operadores_mismo_corredor, datos_evento, usar_colega
):
    autor, colega = operadores_mismo_corredor
    segundo = colega if usar_colega else autor
    registro = S.guardar(autor, datos_evento, modo="factores", factores={8: "0.4"})
    primera_dentro = threading.Event()
    liberar_primera = threading.Event()
    errores = queue.Queue()
    pid_segunda = queue.Queue()
    from servicios.calificaciones import registrar_cambio as registrar_real

    def registrar_con_pausa(**kwargs):
        if threading.current_thread().name == "nuam-primera":
            primera_dentro.set()
            if not liberar_primera.wait(12):
                raise TimeoutError("No se liberó la primera escritura")
        return registrar_real(**kwargs)

    def escribir(usuario_id, valor):
        close_old_connections()
        try:
            usuario = get_user_model().objects.get(pk=usuario_id)
            if threading.current_thread().name == "nuam-segunda":
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_backend_pid()")
                    pid_segunda.put(cursor.fetchone()[0])
            S.guardar(
                usuario,
                datos_evento,
                modo="factores",
                factores={8: valor},
                pk=registro.pk,
            )
        except Exception as exc:
            errores.put(exc)
        finally:
            connection.close()

    primera = threading.Thread(
        target=escribir, args=(autor.pk, "0.45"), name="nuam-primera"
    )
    segunda = threading.Thread(
        target=escribir, args=(segundo.pk, "0.6"), name="nuam-segunda"
    )
    with patch(
        "servicios.calificaciones.registrar_cambio", side_effect=registrar_con_pausa
    ):
        primera.start()
        try:
            assert primera_dentro.wait(8), (
                "La primera escritura no llegó a la auditoría"
            )
            segunda.start()
            pid = pid_segunda.get(timeout=8)
            esperando_bloqueo = False
            limite = time.monotonic() + 8
            while time.monotonic() < limite:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT wait_event_type FROM pg_stat_activity WHERE pid = %s",
                        [pid],
                    )
                    estado = cursor.fetchone()
                if estado and estado[0] == "Lock":
                    esperando_bloqueo = True
                    break
                time.sleep(0.05)
            assert esperando_bloqueo, (
                "La segunda escritura no esperó el bloqueo de la fila"
            )
        finally:
            liberar_primera.set()
            primera.join(timeout=12)
            if segunda.ident is not None:
                segunda.join(timeout=12)
    assert not primera.is_alive() and not segunda.is_alive()
    assert errores.empty(), list(errores.queue)
    assert registro.factores.get(num_columna=8).factor == Decimal("0.60000000")
    cambios = list(
        RegistroLog.objects.filter(
            registro_id=registro.pk, accion="MODIFICACION"
        ).order_by("id")
    )
    assert [c.usuario_id for c in cambios] == [autor.pk, segundo.pk]
    assert all(c.corredor_id == autor.corredor_id for c in cambios)
    assert cambios[0].despues == cambios[1].antes
    assert cambios[0].antes["factores"][0]["factor"] == "0.40000000"
    assert cambios[1].antes["factores"][0]["factor"] == "0.45000000"
    assert cambios[1].despues["factores"][0]["factor"] == "0.60000000"
