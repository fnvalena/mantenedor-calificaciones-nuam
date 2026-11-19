import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group


@pytest.fixture
def corredores(db):
    grupo = Group.objects.get(name="corredor")
    usuarios = []
    for nombre in ("corredor_a", "corredor_b"):
        u = get_user_model().objects.create_user(
            username=nombre, email=f"{nombre}@example.com", password="ClaveSegura-2026!"
        )
        u.groups.add(grupo)
        usuarios.append(u)
    return usuarios


@pytest.fixture
def datos_evento(db):
    from datetime import date

    from calificaciones.models import Instrumento, Mercado

    m, _ = Mercado.objects.get_or_create(nombre="Acciones")
    i = Instrumento.objects.create(
        mercado=m, codigo="NUAM", nombre="Instrumento de prueba"
    )
    return {
        "instrumento": i,
        "ejercicio": 2026,
        "fecha_pago": date(2026, 11, 19),
        "secuencia_evento": 10001,
    }
