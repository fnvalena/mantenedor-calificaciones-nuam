from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import DatabaseError, transaction
from django.test import Client
from django.utils import timezone

from auditoria.models import LogSeguridad

pytestmark = pytest.mark.django_db


def test_roles_existen_tras_migrar():
    assert set(Group.objects.values_list("name", flat=True)) >= {
        "corredor",
        "administrador",
    }


def test_bloqueo_5_intentos_por_usuario_ip_y_15_minutos(client, corredores):
    from axes.models import AccessAttempt
    from django.conf import settings

    assert settings.AXES_COOLOFF_TIME == timedelta(minutes=15)
    for i in range(5):
        r = client.post(
            "/accounts/login/",
            {"username": corredores[0].username, "password": "incorrecta"},
        )
        assert r.status_code == (429 if i == 4 else 200)
    assert (
        client.post(
            "/accounts/login/",
            {"username": corredores[0].username, "password": "ClaveSegura-2026!"},
        ).status_code
        == 429
    )
    assert (
        client.post(
            "/accounts/login/",
            {"username": corredores[1].username, "password": "ClaveSegura-2026!"},
        ).status_code
        == 302
    )
    AccessAttempt.objects.update(attempt_time=timezone.now() - timedelta(minutes=16))
    assert (
        client.post(
            "/accounts/login/",
            {"username": corredores[0].username, "password": "ClaveSegura-2026!"},
        ).status_code
        == 302
    )
    assert LogSeguridad.objects.filter(evento="BLOQUEO").exists()
    assert "password" not in str(
        list(LogSeguridad.objects.values_list("detalle", flat=True))
    )


def test_cambio_obligatorio_logout_y_sesion(client, corredores):
    from django.conf import settings

    u = corredores[0]
    u.debe_cambiar_clave = True
    u.save()
    client.force_login(u)
    assert client.get("/calificaciones/").url == "/cuentas/clave/cambiar/"
    assert (
        client.post(
            "/cuentas/clave/cambiar/",
            {
                "old_password": "ClaveSegura-2026!",
                "new_password1": "OtraClaveSegura-2026!",
                "new_password2": "OtraClaveSegura-2026!",
            },
        ).status_code
        == 302
    )
    u.refresh_from_db()
    assert not u.debe_cambiar_clave
    assert client.get("/calificaciones/").status_code == 200
    assert settings.SESSION_COOKIE_AGE == 1800
    assert settings.SESSION_SAVE_EVERY_REQUEST
    assert client.post("/accounts/logout/").status_code == 302
    assert client.get("/calificaciones/").status_code == 302
    assert LogSeguridad.objects.filter(evento="CAMBIO_CLAVE").exists()


def test_rechaza_inactivo_claves_largas_y_csrf(corredores):
    c = Client(enforce_csrf_checks=True)
    assert c.post("/accounts/login/", {}).status_code == 403
    with pytest.raises(ValidationError):
        validate_password("x" * 129)
    u = corredores[0]
    u.is_active = False
    u.save()
    respuesta = Client().post(
        "/accounts/login/", {"username": u.username, "password": "ClaveSegura-2026!"}
    )
    assert respuesta.status_code == 200
    assert "_auth_user_id" not in respuesta.wsgi_request.session


def test_logs_no_se_pueden_editar_ni_borrar():
    fila = LogSeguridad.objects.create(evento="LOGIN_FALLIDO", ip="127.0.0.1")
    with pytest.raises(DatabaseError), transaction.atomic():
        LogSeguridad.objects.filter(pk=fila.pk).update(evento="LOGIN_OK")
    with pytest.raises(DatabaseError), transaction.atomic():
        fila.delete()


def test_usuario_sin_rol_no_accede_y_anonimo_redirige(client):
    assert client.get("/calificaciones/").status_code == 302
    u = get_user_model().objects.create_user(
        username="sinrol", email="sinrol@example.com"
    )
    client.force_login(u)
    assert client.get("/calificaciones/").status_code == 403
    assert client.get("/cuentas/usuarios/").status_code == 403


def test_sesion_expirada_no_permite_acceso(client, corredores):
    from django.contrib.sessions.models import Session

    client.force_login(corredores[0])
    assert client.get("/calificaciones/").status_code == 200
    Session.objects.filter(session_key=client.session.session_key).update(
        expire_date=timezone.now() - timedelta(seconds=1)
    )
    assert client.get("/calificaciones/").status_code == 302
