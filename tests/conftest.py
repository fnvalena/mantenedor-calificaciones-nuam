import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group


@pytest.fixture
def corredores(db):
    """Dos operadores de DOS corredores distintos (A y B): se usan para
    probar el aislamiento ENTRE corredores."""
    from cuentas.models import Corredor

    grupo = Group.objects.get(name="corredor")
    corredor_a = Corredor.objects.create(rut="76111222-3", razon_social="Corredora A")
    corredor_b = Corredor.objects.create(rut="76333444-5", razon_social="Corredora B")
    usuarios = []
    for nombre, corredor in (("corredor_a", corredor_a), ("corredor_b", corredor_b)):
        u = get_user_model().objects.create_user(
            username=nombre,
            email=f"{nombre}@example.com",
            password="ClaveSegura-2026!",
            corredor=corredor,
        )
        u.groups.add(grupo)
        usuarios.append(u)
    return usuarios


@pytest.fixture
def operadores_mismo_corredor(db):
    """Dos operadores (dos Usuario distintos) que pertenecen AL MISMO
    corredor: deben compartir las calificaciones de ese corredor."""
    from cuentas.models import Corredor

    grupo = Group.objects.get(name="corredor")
    corredor = Corredor.objects.create(rut="76555666-7", razon_social="Corredora Compartida")
    usuarios = []
    for nombre in ("operador_1", "operador_2"):
        u = get_user_model().objects.create_user(
            username=nombre,
            email=f"{nombre}@example.com",
            password="ClaveSegura-2026!",
            corredor=corredor,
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
